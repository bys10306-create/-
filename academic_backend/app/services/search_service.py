"""Unified search across courses and exam papers.

The implementation sticks to `LIKE`/`ilike` so the same query works on SQLite
and PostgreSQL without dialect-specific full-text extensions. Rows are
pre-filtered in the database and then ranked in Python, which keeps the
comparison logic portable and easy to read.
"""
import json
from dataclasses import dataclass
from typing import List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.exam_paper import ExamPaper, PaperContent, PaperStatus
from app.models.user import User

SCOPE_ALL = "all"
SCOPE_COURSES = "courses"
SCOPE_PAPERS = "papers"

SCOPES = {SCOPE_ALL, SCOPE_COURSES, SCOPE_PAPERS}

MIN_QUERY_LENGTH = 2

# Titles weigh more than descriptions, which weigh more than body content.
TITLE_RANK = 3
DESCRIPTION_RANK = 2
BODY_RANK = 1
_RANKS = (TITLE_RANK, DESCRIPTION_RANK, BODY_RANK)


@dataclass
class SearchHit:
    """One result, normalized so the frontend can render a mixed list."""

    kind: str  # "course" | "paper"
    id: int
    title: str
    snippet: str
    rank: int
    link: str
    is_published: bool
    created_at: Optional[str] = None
    status: Optional[str] = None


# Escape character used for user input inside LIKE patterns. An explicit
# `ESCAPE` clause is required because SQLite has no default escape character
# while PostgreSQL defaults to a backslash.
LIKE_ESCAPE = "/"


def _like_pattern(term: str) -> str:
    """Build a case-insensitive LIKE pattern, escaping user wildcards."""
    escaped = (
        term.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )
    return f"%{escaped}%"


def _ilike(pattern: str, column):
    """Case-insensitive LIKE with an explicit, portable ESCAPE clause."""
    return column.ilike(pattern, escape=LIKE_ESCAPE)


def _ilike_filter(term: str, *columns) -> object:
    """A SQL `OR` of `ILIKE` over the given columns, skipping NULL columns."""
    pattern = _like_pattern(term)
    clauses = [_ilike(pattern, column) for column in columns if column is not None]
    return or_(*clauses)


def _rank(term: str, *values) -> Optional[int]:
    """Highest rank matched by any value, or `None` when nothing matches."""
    needle = term.lower()
    matched: Optional[int] = None
    for index, value in enumerate(values):
        if not value:
            continue
        rank = _RANKS[index] if index < len(_RANKS) else BODY_RANK
        if needle in str(value).lower():
            matched = rank if matched is None else max(matched, rank)
    return matched


def _snippet(text: Optional[str], term: str, length: int = 140) -> str:
    """A single-line excerpt centred on the first match."""
    if not text:
        return ""
    collapsed = " ".join(str(text).split())
    index = collapsed.lower().find(term.lower())
    if index < 0:
        return collapsed[:length]
    start = max(0, index - length // 3)
    prefix = "…" if start else ""
    suffix = "…" if start + length < len(collapsed) else ""
    return prefix + collapsed[start:start + length] + suffix


class SearchService:
    def __init__(self, db: Session):
        self.db = db

    def search_courses(self, term: str, user: User) -> List[SearchHit]:
        """Published courses for everyone, plus the current user's own drafts.

        An admin sees every course, drafts included, for moderation.
        """
        query = self.db.query(Course)
        if user.role != "admin":
            query = query.filter(
                or_(Course.is_published.is_(True), Course.instructor_id == user.id)
            )
        query = query.filter(_ilike_filter(term, Course.title, Course.description, Course.category))

        hits: List[SearchHit] = []
        for course in query.all():
            rank = _rank(term, course.title, course.description, course.category)
            if rank is None:
                continue
            hits.append(
                SearchHit(
                    kind="course",
                    id=course.id,
                    title=course.title,
                    snippet=_snippet(course.description, term),
                    rank=rank,
                    link=f"/courses/{course.id}",
                    is_published=bool(course.is_published),
                    created_at=course.created_at.isoformat() if course.created_at else None,
                )
            )
        return hits

    def _papers_with_matching_content(self, term: str, user: User) -> set:
        """Paper ids whose generated AI content mentions the term.

        JSON columns are stored with non-ASCII characters escaped, so a SQL
        `LIKE` over the raw column can never match Arabic text. Rows are
        therefore narrowed in the database to the papers the user may read and
        then compared in Python, which behaves the same on SQLite/PostgreSQL.
        """
        query = self.db.query(PaperContent.paper_id, PaperContent.content_data)
        if user.role != "admin":
            query = query.join(ExamPaper, ExamPaper.id == PaperContent.paper_id).filter(
                ExamPaper.owner_id == user.id
            )

        needle = term.lower()
        matches = set()
        for paper_id, content_data in query.all():
            if not content_data:
                continue
            if needle in json.dumps(content_data, ensure_ascii=False).lower():
                matches.add(paper_id)
        return matches

    def search_papers(self, term: str, user: User) -> List[SearchHit]:
        """Papers the user may read: their own, or everything for an admin."""
        content_matches = self._papers_with_matching_content(term, user)

        query = self.db.query(ExamPaper)
        if user.role != "admin":
            query = query.filter(ExamPaper.owner_id == user.id)

        # Papers are kept when the term is in their metadata or in the content
        # the AI generated for them, otherwise a body-only match would be
        # filtered out before it can be ranked.
        text_match = _ilike_filter(term, ExamPaper.title, ExamPaper.description, ExamPaper.tags)
        if content_matches:
            query = query.filter(or_(text_match, ExamPaper.id.in_(content_matches)))
        else:
            query = query.filter(text_match)

        hits: List[SearchHit] = []
        for paper in query.all():
            rank = _rank(term, paper.title, paper.description, paper.tags)
            if rank is None and paper.id in content_matches:
                rank = BODY_RANK
            if rank is None:
                continue
            hits.append(
                SearchHit(
                    kind="paper",
                    id=paper.id,
                    title=paper.title,
                    snippet=_snippet(paper.description, term) or "مطابقة داخل المحتوى المولّد",
                    rank=rank,
                    link=f"/papers/{paper.id}",
                    is_published=paper.status == PaperStatus.COMPLETED,
                    created_at=paper.created_at.isoformat() if paper.created_at else None,
                    status=paper.status.value if paper.status else None,
                )
            )
        return hits

    def search(self, term: str, user: User, scope: str = SCOPE_ALL, limit: int = 20) -> List[SearchHit]:
        """Search the requested scope and return the best matches first."""
        term = term.strip()
        if len(term) < MIN_QUERY_LENGTH:
            return []
        scope = scope if scope in SCOPES else SCOPE_ALL

        hits: List[SearchHit] = []
        if scope in {SCOPE_ALL, SCOPE_COURSES}:
            hits.extend(self.search_courses(term, user))
        if scope in {SCOPE_ALL, SCOPE_PAPERS}:
            hits.extend(self.search_papers(term, user))

        # Best rank first; newest first inside the same rank. ISO-8601 strings
        # compare chronologically, so no extra parsing is needed.
        hits.sort(key=lambda hit: (hit.rank, hit.created_at or ""), reverse=True)
        return hits[:limit]
