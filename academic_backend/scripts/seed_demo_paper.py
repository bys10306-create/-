"""Seed a demo exam paper with an approved mind map for 6th-scientific math.

Run from academic_backend/:
    .venv\\Scripts\\python.exe scripts\\seed_demo_paper.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal, init_db  # noqa: E402
from app.models.exam_paper import (  # noqa: E402
    ContentType,
    ExamPaper,
    PaperContent,
    PaperStatus,
    ReviewStatus,
)
from app.models.user import User  # noqa: E402

TITLE = "ملزمة تجريبية: المشتقات (السادس العلمي)"

MIND_MAP = {
    "name": "المشتقات",
    "children": [
        {
            "name": "قواعد أساسية",
            "children": [
                {"name": "مشتق الثابت = 0"},
                {"name": "مشتق x^n = n·x^(n-1)"},
                {"name": "مشتق e^x = e^x"},
                {"name": "مشتق ln(x) = 1/x"},
            ],
        },
        {
            "name": "قواعد العمليات",
            "children": [
                {"name": "الجمع: (f + g)′ = f′ + g′"},
                {"name": "الضرب: (f·g)′ = f′g + f g′"},
                {"name": "القسمة: (f/g)′ = (f′g − f g′)/g²"},
                {"name": "السلسلة: (f(g(x)))′ = f′(g(x))·g′(x)"},
            ],
        },
        {
            "name": "تطبيقات",
            "children": [
                {"name": "الميل اللحظي للمنحنى"},
                {"name": "القيم العظمى والصغرى"},
                {"name": "الحركة: السرعة = مشتق الموقع"},
            ],
        },
    ],
}

PLAIN_TEXT = """المشتقات - السادس العلمي
قواعد الاشتقاق الأساسية: الثابت، القوة، الدالة الأسية واللوغاريتمية.
قواعد العمليات: الجمع والضرب والقسمة وقاعدة السلسلة.
تطبيقات: الميل اللحظي، القيم العظمى والصغرى، ومسائل الحركة.
"""


def main() -> None:
    init_db()
    session = SessionLocal()
    try:
        admin = session.query(User).filter(User.role == "admin").first()
        existing = session.query(ExamPaper).filter(ExamPaper.title == TITLE).first()
        if existing is not None:
            print(f"[=] paper already exists id={existing.id}")
            return

        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        file_name = "demo_derivatives.txt"
        file_path = os.path.join(settings.UPLOAD_DIR, file_name)
        with open(file_path, "w", encoding="utf-8") as handle:
            handle.write(PLAIN_TEXT)

        paper = ExamPaper(
            title=TITLE,
            description="ورقة تجريبية تُظهر المخطط الذهني المعتمد دون تشغيل خدمة AI.",
            tags="تجريبي,رياضيات,مشتقات",
            file_path=file_path,
            file_name=file_name,
            file_size=os.path.getsize(file_path),
            file_type="txt",
            status=PaperStatus.COMPLETED,
            page_count=1,
            owner_id=admin.id if admin else None,
        )
        session.add(paper)
        session.flush()

        session.add(PaperContent(
            paper_id=paper.id,
            content_type=ContentType.MIND_MAP,
            content_data=MIND_MAP,
            original_text=PLAIN_TEXT,
            review_status=ReviewStatus.APPROVED,
            reviewed_by=admin.id if admin else None,
        ))
        session.commit()
        print(f"[+] demo paper created id={paper.id} with an approved mind map")
    finally:
        session.close()


if __name__ == "__main__":
    main()
