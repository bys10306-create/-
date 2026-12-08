import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
import uuid

from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException

from app.models.exam_paper import (
    ExamPaper,
    PaperContent,
    PaperStatus,
    ContentType,
    ProcessingLog,
    ExamAttempt,
    ReviewStatus,
)
from app.schemas.exam_paper import ExamPaperCreate, ExamPaperUpdate, ProcessingRequest, ContentType as SchemaContentType
from app.services.ai_service import ai_service
from app.core.config import settings


class ExamPaperService:
    def __init__(self, db: Session):
        self.db = db
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(exist_ok=True)
    
    def _resolve_stored_file_path(self, file_path: str) -> Path:
        """Resolve legacy relative upload paths against the canonical directory."""
        path = Path(file_path)
        if path.is_absolute():
            return path

        lower_parts = [part.lower() for part in path.parts]
        if "uploads" in lower_parts:
            upload_index = len(lower_parts) - 1 - lower_parts[::-1].index("uploads")
            return self.upload_dir.joinpath(*path.parts[upload_index + 1:])
        return self.upload_dir / path

    def _save_file(self, file: UploadFile) -> tuple[str, int, str]:
        """Save uploaded file and return (file_path, file_size, file_type)"""
        # Generate unique filename
        ext = Path(file.filename).suffix.lower()
        unique_name = f"{uuid.uuid4()}{ext}"
        file_path = self.upload_dir / unique_name
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = file_path.stat().st_size
        file_type = ext.lstrip(".")
        
        # Validate file size
        if file_size > settings.MAX_FILE_SIZE:
            os.remove(file_path)
            raise HTTPException(status_code=400, detail="File size exceeds maximum allowed size")
        
        # Validate file type
        if ext not in settings.ALLOWED_EXTENSIONS:
            os.remove(file_path)
            raise HTTPException(status_code=400, detail="File type not allowed")
        
        return str(file_path), file_size, file_type
    
    def _add_log(self, paper_id: int, step: str, status: str, message: str = None):
        """Add processing log entry"""
        log = ProcessingLog(
            paper_id=paper_id,
            step=step,
            status=status,
            message=message
        )
        self.db.add(log)
        self.db.commit()
    
    def create_paper(self, file: UploadFile, data: ExamPaperCreate, owner_id: int | None = None) -> ExamPaper:
        """Create new exam paper from uploaded file"""
        file_path, file_size, file_type = self._save_file(file)

        paper = ExamPaper(
            title=data.title,
            description=data.description,
            tags=data.tags,
            file_path=file_path,
            file_name=file.filename,
            file_size=file_size,
            file_type=file_type,
            status=PaperStatus.UPLOADED,
            owner_id=owner_id,
        )

        self.db.add(paper)
        self.db.commit()
        self.db.refresh(paper)

        self._add_log(paper.id, "upload", "completed", f"File {file.filename} uploaded successfully")

        return paper
    
    def get_paper(self, paper_id: int) -> Optional[ExamPaper]:
        """Get exam paper by ID"""
        return self.db.query(ExamPaper).filter(ExamPaper.id == paper_id).first()
    
    def get_papers(self, skip: int = 0, limit: int = 100, owner_id: int | None = None) -> List[ExamPaper]:
        """Get exam papers, optionally restricted to one owner."""
        query = self.db.query(ExamPaper)
        if owner_id is not None:
            query = query.filter(ExamPaper.owner_id == owner_id)
        return query.order_by(ExamPaper.created_at.desc()).offset(skip).limit(limit).all()
    
    def update_paper(self, paper_id: int, data: ExamPaperUpdate) -> Optional[ExamPaper]:
        """Update exam paper metadata"""
        paper = self.get_paper(paper_id)
        if not paper:
            return None
        
        if data.title is not None:
            paper.title = data.title
        if data.description is not None:
            paper.description = data.description
        if data.tags is not None:
            paper.tags = data.tags
        
        self.db.commit()
        self.db.refresh(paper)
        return paper
    
    def delete_paper(self, paper_id: int) -> bool:
        """Delete exam paper and associated file"""
        paper = self.get_paper(paper_id)
        if not paper:
            return False
        
        # Delete file
        try:
            os.remove(self._resolve_stored_file_path(paper.file_path))
        except OSError:
            pass
        
        self.db.delete(paper)
        self.db.commit()
        return True
    
    def queue_paper(self, paper_id: int) -> ExamPaper:
        """Claim a paper for one background processing job."""
        paper = self.get_paper(paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")

        updated = self.db.query(ExamPaper).filter(
            ExamPaper.id == paper_id,
            ExamPaper.status != PaperStatus.PROCESSING,
        ).update(
            {ExamPaper.status: PaperStatus.PROCESSING},
            synchronize_session=False,
        )
        if updated == 0:
            self.db.rollback()
            raise HTTPException(status_code=400, detail="Paper is already being processed")

        self.db.commit()
        self._add_log(paper_id, "processing", "queued", "Paper processing job queued")
        paper = self.get_paper(paper_id)
        if paper is not None:
            # `expire_on_commit=False` keeps the pre-update object in the
            # identity map, so it has to be refreshed to show the new status.
            self.db.refresh(paper)
        return paper

    async def process_paper(self, paper_id: int, request: ProcessingRequest) -> ExamPaper:
        """Process exam paper and generate content"""
        paper = self.get_paper(paper_id)
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        
        # Update status to processing
        paper.status = PaperStatus.PROCESSING
        self.db.commit()
        
        self._add_log(paper_id, "text_extraction", "started", "Extracting text from file")
        
        try:
            # Extract text from file
            file_path = self._resolve_stored_file_path(paper.file_path)
            text = await ai_service.extract_text_from_file(str(file_path))
            paper.page_count = len(text.split("\n"))  # Rough estimate
            
            self._add_log(paper_id, "text_extraction", "completed", f"Extracted {len(text)} characters")
            
            # Convert content types
            content_types = [ct.value for ct in request.content_types]
            
            self._add_log(paper_id, "content_generation", "started", f"Generating: {', '.join(content_types)}")
            
            # Generate content using AI
            results = await ai_service.process_paper_content(text, content_types)
            
            # Save generated content. Re-processing updates the existing row
            # instead of creating duplicate content for the same paper/type.
            # Every generated block starts again in the `pending` review state.
            original_text = text[:5000] if len(text) > 5000 else text
            for content_type, content_data in results.items():
                paper_content = self.get_content_by_type(paper_id, ContentType(content_type))
                if paper_content:
                    paper_content.content_data = content_data
                    paper_content.original_text = original_text
                    paper_content.ai_content_data = content_data
                    paper_content.review_status = ReviewStatus.PENDING
                    paper_content.reviewed_by = None
                    paper_content.reviewed_at = None
                    paper_content.review_note = None
                else:
                    self.db.add(PaperContent(
                        paper_id=paper_id,
                        content_type=ContentType(content_type),
                        content_data=content_data,
                        original_text=original_text,
                        ai_content_data=content_data,
                        review_status=ReviewStatus.PENDING,
                    ))
            
            self.db.commit()
            
            self._add_log(paper_id, "content_generation", "completed", "All content generated successfully")
            
            # Update status
            paper.status = PaperStatus.COMPLETED
            self.db.commit()
            self.db.refresh(paper)
            
        except Exception as e:
            paper.status = PaperStatus.FAILED
            self.db.commit()
            self._add_log(paper_id, "processing", "failed", str(e))
            # The cause is kept so the job runner can still tell a transient
            # provider outage (retryable) from a permanent misconfiguration.
            raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}") from e
        
        return paper
    
    def get_paper_contents(self, paper_id: int) -> List[PaperContent]:
        """Get all generated contents for a paper"""
        return self.db.query(PaperContent).filter(PaperContent.paper_id == paper_id).all()
    
    def get_paper_logs(self, paper_id: int) -> List[ProcessingLog]:
        """Get processing logs for a paper"""
        return self.db.query(ProcessingLog).filter(ProcessingLog.paper_id == paper_id).order_by(ProcessingLog.created_at).all()
    
    def get_content_by_type(self, paper_id: int, content_type: ContentType) -> Optional[PaperContent]:
        """Get specific content type for a paper"""
        return self.db.query(PaperContent).filter(
            PaperContent.paper_id == paper_id,
            PaperContent.content_type == content_type
        ).first()

    # ---- Human review (human-in-the-loop) ----
    def get_content_by_id(self, content_id: int) -> Optional[PaperContent]:
        return self.db.query(PaperContent).filter(PaperContent.id == content_id).first()

    def list_pending_reviews(self, paper_id: Optional[int] = None) -> List[PaperContent]:
        query = self.db.query(PaperContent).filter(
            PaperContent.review_status == ReviewStatus.PENDING,
        )
        if paper_id is not None:
            query = query.filter(PaperContent.paper_id == paper_id)
        return query.order_by(PaperContent.paper_id, PaperContent.content_type).all()

    def review_content(
        self,
        content_id: int,
        reviewer_id: Optional[int],
        status: ReviewStatus,
        note: Optional[str] = None,
    ) -> PaperContent:
        content = self.get_content_by_id(content_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        if status not in {ReviewStatus.APPROVED, ReviewStatus.REJECTED}:
            raise HTTPException(status_code=400, detail="Invalid review status")
        if status == ReviewStatus.REJECTED and not (note or "").strip():
            raise HTTPException(status_code=400, detail="A note is required when rejecting content")

        content.review_status = status
        content.reviewed_by = reviewer_id
        content.reviewed_at = datetime.now(timezone.utc)
        content.review_note = note
        self.db.commit()
        self.db.refresh(content)
        self._add_log(content.paper_id, f"review_{content.content_type.value}", status.value, note or "تم وضع علامة يدوية على المحتوى المولّد")
        return content

    def edit_content(
        self,
        content_id: int,
        reviewer_id: Optional[int],
        content_data: Dict[str, Any],
        note: Optional[str] = None,
        original_text: Optional[str] = None,
    ) -> PaperContent:
        content = self.get_content_by_id(content_id)
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        if not content_data:
            raise HTTPException(status_code=400, detail="Edited content cannot be empty")

        if content.ai_content_data is None:
            content.ai_content_data = content.content_data
        content.content_data = content_data
        if original_text is not None:
            content.original_text = original_text
        content.review_status = ReviewStatus.EDITED
        content.reviewed_by = reviewer_id
        content.reviewed_at = datetime.now(timezone.utc)
        content.review_note = note
        self.db.commit()
        self.db.refresh(content)
        self._add_log(content.paper_id, f"review_{content.content_type.value}", ReviewStatus.EDITED.value, note or "تم تعديل المحتوى يدوياً قبل النشر")
        return content

    def get_original_text(self, paper_id: int) -> Optional[str]:
        """Get the original extracted text for a paper"""
        content = self.db.query(PaperContent).filter(
            PaperContent.paper_id == paper_id,
            PaperContent.original_text.isnot(None)
        ).order_by(PaperContent.created_at.desc()).first()
        if content and content.original_text:
            return content.original_text
        return None

    def get_tags(self, owner_id: int | None = None) -> List[str]:
        """Get unique tags across papers, optionally restricted to one owner."""
        query = self.db.query(ExamPaper.tags).filter(ExamPaper.tags.isnot(None))
        if owner_id is not None:
            query = query.filter(ExamPaper.owner_id == owner_id)
        rows = query.all()
        tags = set()
        for (tag_str,) in rows:
            for t in tag_str.split(","):
                t = t.strip()
                if t:
                    tags.add(t)
        return sorted(tags)

    def get_quiz_questions(self, paper_id: int) -> List[dict]:
        """Get the stored quiz questions for a paper (empty list if none)."""
        quiz = self.get_content_by_type(paper_id, ContentType.QUIZ)
        if not quiz or not quiz.content_data:
            return []
        return quiz.content_data.get("questions", [])

    async def grade_exam(self, paper_id: int, answers: List[dict], user_id: int | None = None) -> dict:
        """Grade a quiz submission and store the attempt. Returns grading result dict."""
        questions = self.get_quiz_questions(paper_id)
        if not questions:
            raise ValueError("No quiz available for this paper. Generate the quiz content first.")

        result = await ai_service.grade_quiz(questions, answers)

        attempt = ExamAttempt(
            paper_id=paper_id,
            user_id=user_id,
            score=result["score"],
            total=result["total"],
            passed=result["passed"],
            answers=answers,
            results=result["results"],
        )
        self.db.add(attempt)
        self.db.commit()
        self.db.refresh(attempt)

        result["attempt_id"] = attempt.id
        return result

    def get_attempts(self, paper_id: int) -> List[ExamAttempt]:
        """Get all grading attempts for a paper (most recent first)."""
        return self.db.query(ExamAttempt).filter(
            ExamAttempt.paper_id == paper_id
        ).order_by(ExamAttempt.created_at.desc()).all()