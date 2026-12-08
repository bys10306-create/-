from typing import List
from urllib.parse import quote
from fastapi import APIRouter, Depends, File, UploadFile, Form, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.exam_paper_service import ExamPaperService
from app.services.processing_tasks import schedule_paper_processing
from app.services.subscription_service import SubscriptionService
from app.services.notification_service import NotificationService, TYPE_CONTENT_REVIEW
from app.schemas.exam_paper import (
    ExamPaperCreate, ExamPaperUpdate, ExamPaperResponse,
    PaperContentResponse, ProcessingRequest, ProcessingResponse,
    UploadResponse, ProcessingLogResponse, ContentType,
    GradeRequest, GradeResponse, ExamAttemptResponse,
    ReviewDecision, ReviewEdit,
)
from app.models.exam_paper import PaperStatus, ReviewStatus
from app.api.routers.auth import get_current_user
from app.models.user import User


router = APIRouter(prefix="/exam-papers", tags=["Exam Papers"])


@router.post("/upload", response_model=UploadResponse)
async def upload_exam_paper(
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str = Form(None),
    tags: str = Form(None),
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a new exam paper file. Authentication is required."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    service = ExamPaperService(db)

    data = ExamPaperCreate(title=title, description=description, tags=tags)
    paper = service.create_paper(file, data, owner_id=current_user.id)

    return UploadResponse(
        paper=ExamPaperResponse.model_validate(paper),
        message="Exam paper uploaded successfully"
    )


@router.get("", response_model=List[ExamPaperResponse])
async def list_exam_papers(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: PaperStatus = Query(None),
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List the current user's exam papers, or all papers for an admin."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    service = ExamPaperService(db)
    owner_id = None if current_user.role == "admin" else current_user.id
    papers = service.get_papers(skip=skip, limit=limit, owner_id=owner_id)
    
    if status:
        papers = [p for p in papers if p.status == status]
    
    return [ExamPaperResponse.model_validate(p) for p in papers]


@router.get("/tags", response_model=List[str])
async def list_tags(
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get tags from papers the current user is allowed to access."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")

    service = ExamPaperService(db)
    owner_id = None if current_user.role == "admin" else current_user.id
    return service.get_tags(owner_id=owner_id)


@router.get("/{paper_id}", response_model=ExamPaperResponse)
async def get_exam_paper(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get an exam paper owned by the current user (admins may access all)."""
    service = ExamPaperService(db)
    paper = _ensure_paper_access(service.get_paper(paper_id), current_user)
    return ExamPaperResponse.model_validate(paper)


def _require_auth(current_user: User | None) -> User:
    """Return the authenticated user or raise 401."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return current_user


def _ensure_paper_access(paper, current_user: User | None):
    """Require authentication and ownership (or admin role) for paper access."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if paper is None:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    if paper.owner_id is None and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="This paper has no owner and is restricted to admins")
    if paper.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="You do not have permission to access this paper")
    return paper


def _ensure_owner(paper, current_user: User | None):
    """Require authentication and ownership (or admin role) for modifications."""
    _ensure_paper_access(paper, current_user)
    return paper


@router.patch("/{paper_id}", response_model=ExamPaperResponse)
async def update_exam_paper(
    paper_id: int,
    data: ExamPaperUpdate,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update exam paper metadata"""
    service = ExamPaperService(db)
    paper = service.get_paper(paper_id)
    _ensure_owner(paper, current_user)

    paper = service.update_paper(paper_id, data)
    return ExamPaperResponse.model_validate(paper)


@router.delete("/{paper_id}")
async def delete_exam_paper(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete exam paper"""
    service = ExamPaperService(db)
    paper = service.get_paper(paper_id)
    _ensure_owner(paper, current_user)

    success = service.delete_paper(paper_id)
    if not success:
        raise HTTPException(status_code=404, detail="Exam paper not found")
    
    return {"message": "Exam paper deleted successfully"}


@router.post("/{paper_id}/process", response_model=ProcessingResponse)
async def process_exam_paper(
    paper_id: int,
    request: ProcessingRequest,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Queue processing for an owned exam paper and return immediately."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)

    # AI generations are a metered plan resource: one unit per content type.
    billing = SubscriptionService(db)
    if current_user is not None:
        billing.enforce(current_user, "ai_generations")
        billing.consume_ai_generation(current_user.id, max(len(request.content_types), 1))

    queued_paper = service.queue_paper(paper_id)
    handle = schedule_paper_processing(
        paper_id,
        [content_type.value for content_type in request.content_types],
    )

    return ProcessingResponse(
        paper_id=paper_id,
        status=queued_paper.status,
        message="Paper processing has been queued",
        contents=[],
        queue=handle.queue,
        job_id=handle.job_id,
    )


@router.get("/{paper_id}/contents", response_model=List[PaperContentResponse])
async def get_exam_paper_contents(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all generated contents for an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    contents = service.get_paper_contents(paper_id)
    return [PaperContentResponse.model_validate(c) for c in contents]


@router.get("/{paper_id}/contents/{content_type}", response_model=PaperContentResponse)
async def get_exam_paper_content_by_type(
    paper_id: int,
    content_type: ContentType,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific content type from an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    content = service.get_content_by_type(paper_id, content_type)
    
    if not content:
        raise HTTPException(status_code=404, detail=f"Content type {content_type} not found for this paper")
    
    return PaperContentResponse.model_validate(content)


@router.get("/{paper_id}/reviews/pending", response_model=List[PaperContentResponse])
async def get_pending_reviews(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List AI content blocks of a paper that still need a human review."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    return [
        PaperContentResponse.model_validate(content)
        for content in service.list_pending_reviews(paper_id)
    ]


@router.post("/contents/{content_id}/approve", response_model=PaperContentResponse)
async def approve_content(
    content_id: int,
    data: ReviewDecision,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Approve an AI content block for publishing (owner or admin)."""
    user = _require_auth(current_user)
    service = ExamPaperService(db)
    content = service.get_content_by_id(content_id)
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    _ensure_paper_access(service.get_paper(content.paper_id), user)
    return PaperContentResponse.model_validate(
        service.review_content(content_id, user.id, ReviewStatus.APPROVED, data.note)
    )


@router.post("/contents/{content_id}/reject", response_model=PaperContentResponse)
async def reject_content(
    content_id: int,
    data: ReviewDecision,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reject an AI content block; a note explaining why is required."""
    user = _require_auth(current_user)
    service = ExamPaperService(db)
    content = service.get_content_by_id(content_id)
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    _ensure_paper_access(service.get_paper(content.paper_id), user)
    paper = service.get_paper(content.paper_id)
    reviewed = service.review_content(content_id, user.id, ReviewStatus.REJECTED, data.note)

    # Tell the owner when an admin rejects their AI content, so it is not silent.
    if paper is not None and paper.owner_id and paper.owner_id != user.id:
        NotificationService(db).create(
            user_id=paper.owner_id,
            type=TYPE_CONTENT_REVIEW,
            title="محتوى يحتاج تصحيحاً",
            body=(
                f"رفض المشرف محتوى «{content.content_type}» في الملزمة «{paper.title}». "
                f"السبب: {data.note}"
            ),
            link=f"/papers/{paper.id}",
        )
    return PaperContentResponse.model_validate(reviewed)


@router.put("/contents/{content_id}", response_model=PaperContentResponse)
async def edit_content(
    content_id: int,
    data: ReviewEdit,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Edit an AI content block manually; the original AI output is preserved."""
    user = _require_auth(current_user)
    service = ExamPaperService(db)
    content = service.get_content_by_id(content_id)
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    _ensure_paper_access(service.get_paper(content.paper_id), user)
    return PaperContentResponse.model_validate(
        service.edit_content(
            content_id,
            user.id,
            data.content_data,
            note=data.note,
            original_text=data.original_text,
        )
    )


@router.get("/{paper_id}/text")
async def get_exam_paper_text(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get the original extracted text for an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    text = service.get_original_text(paper_id)
    if text is None:
        raise HTTPException(status_code=404, detail="No extracted text available. Process the paper first.")
    return {"paper_id": paper_id, "text": text}


@router.get("/{paper_id}/export/{content_type}")
async def export_exam_paper_content(
    paper_id: int,
    content_type: ContentType,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export generated content from an accessible exam paper."""
    from fastapi.responses import PlainTextResponse

    service = ExamPaperService(db)
    paper = _ensure_paper_access(service.get_paper(paper_id), current_user)

    content = service.get_content_by_type(paper_id, content_type)
    if not content:
        raise HTTPException(status_code=404, detail=f"Content type {content_type} not found for this paper")

    data = content.content_data
    lines = [f"# {paper.title}", "", f"## نوع المحتوى: {content_type}", ""]

    if content_type == "summary":
        lines.append(data.get("summary", ""))
        if data.get("key_points"):
            lines.append("")
            lines.append("### النقاط الرئيسية")
            for i, p in enumerate(data["key_points"], 1):
                lines.append(f"{i}. {p}")
    elif content_type == "explanation":
        lines.append(data.get("explanation", ""))
    elif content_type == "video_script":
        lines.append(data.get("script", ""))
    elif content_type == "narration":
        lines.append(data.get("script", ""))
    elif content_type == "mind_map":
        lines.append(f"الموضوع المركزي: {data.get('central_topic', '')}")
        for b in data.get("branches", []):
            lines.append(f"- {b.get('name', '')}")
            for c in b.get("children", []):
                lines.append(f"  - {c.get('name', '')}")
    elif content_type == "illustration":
        for ill in data.get("illustrations", []):
            lines.append(f"- [{ill.get('title', '')}] {ill.get('description', '')}")
    elif content_type == "quiz":
        for i, q in enumerate(data.get("questions", []), 1):
            lines.append(f"{i}. {q.get('question', '')}")
            if q.get("options"):
                for opt in q["options"]:
                    lines.append(f"   - {opt}")
            lines.append(f"   الإجابة: {q.get('answer', '')}")
            if q.get("explanation"):
                lines.append(f"   الشرح: {q['explanation']}")
    elif content_type == "flashcards":
        for i, c in enumerate(data.get("cards", []), 1):
            lines.append(f"{i}. {c.get('front', '')}")
            lines.append(f"   ↳ {c.get('back', '')}")

    text = "\n".join(lines)
    filename = f"{paper.title}_{content_type}.md".replace(" ", "_")
    return PlainTextResponse(
        text,
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"}
    )


@router.get("/{paper_id}/logs", response_model=List[ProcessingLogResponse])
async def get_exam_paper_logs(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get processing logs for an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    logs = service.get_paper_logs(paper_id)
    return [ProcessingLogResponse.model_validate(log) for log in logs]


@router.post("/{paper_id}/grade", response_model=GradeResponse)
async def grade_exam_paper(
    paper_id: int,
    request: GradeRequest,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Auto-grade a quiz submission for an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)

    answers = [a.model_dump() for a in request.answers]
    try:
        result = await service.grade_exam(
            paper_id,
            answers,
            user_id=current_user.id if current_user else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Grading failed: {str(e)}")

    result["paper_id"] = paper_id
    return GradeResponse(**result)


@router.get("/{paper_id}/attempts", response_model=List[ExamAttemptResponse])
async def get_exam_paper_attempts(
    paper_id: int,
    current_user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get grading attempts for an accessible exam paper."""
    service = ExamPaperService(db)
    _ensure_paper_access(service.get_paper(paper_id), current_user)
    attempts = service.get_attempts(paper_id)
    return [ExamAttemptResponse.model_validate(a) for a in attempts]