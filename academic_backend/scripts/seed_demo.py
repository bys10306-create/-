"""Seed a local demo database: users, approved ministry questions.

Run from academic_backend/:
    .venv\\Scripts\\python.exe scripts\\seed_demo.py

Idempotent: existing usernames/questions are skipped.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.question_bank import Question  # noqa: E402
from app.models.user import User  # noqa: E402


DEMO_USERS = [
    ("admin", "admin@demo.local", "مدير المنصة", "admin"),
    ("teacher", "teacher@demo.local", "أستاذ تجريبي", "teacher"),
    ("student", "student@demo.local", "طالب تجريبي", "student"),
]
DEMO_PASSWORD = "secret123"

# (subject, chapter, topic, year, type, text, options, correct, explanation)
DEMO_QUESTIONS = [
    ("رياضيات", "المشتقات", "قواعد الاشتقاق", 2024, "mcq",
     "ما هو مشتق الدالة f(x) = x^2؟",
     ["x", "2x", "x^2", "2"], 1,
     "باستخدام قاعدة القوة: مشتق x^n هو n·x^(n-1)، إذاً مشتق x^2 هو 2x."),
    ("رياضيات", "التفاضل", "المميز", 2023, "mcq",
     "كم عدد الحلول الحقيقية للمعادلة x^2 - 4x + 4 = 0؟",
     ["لا حل", "حل واحد", "حلان", "ثلاثة حلول"], 1,
     "المميز Δ = 16 - 16 = 0، وعندما يكون المميز صفراً يوجد حل واحد مكرر (x = 2)."),
    ("رياضيات", "المثلثات", "متطابقات", 2022, "true_false",
     "sin²(x) + cos²(x) = 1 لكل زاوية x.",
     None, True,
     "هذه المتطابقة المثلثية الأساسية ناتجة عن نظرية فيثاغورس في دائرة الوحدة."),
    ("فيزياء", "الكهرباء", "قانون أوم", 2024, "mcq",
     "مقاومة 10 أوم يمر بها تيار 2 أمبير. ما فرق الجهد عليها؟",
     ["5 فولت", "10 فولت", "20 فولت", "40 فولت"], 2,
     "من قانون أوم: V = I × R = 2 × 10 = 20 فولت."),
    ("فيزياء", "الميكانيك", "الحركة", 2023, "mcq",
     "ما وحدة قياس التسارع في النظام الدولي؟",
     ["نيوتن", "متر/ثانية", "متر/ثانية²", "جول"], 2,
     "التسارع هو تغير السرعة مع الزمن، ووحدته متر لكل ثانية مربعة (m/s²)."),
    ("فيزياء", "الضوء", "الانكسار", 2021, "true_false",
     "ينتقل الضوء من الوسط الأقل كثافة ضوئياً إلى الأكثر كثافة مقترباً من العمود المقام.",
     None, True,
     "عند الانتقال إلى وسط أكبر معامل انكساراً تنحرف الأشعة نحو العمود المقام (قانون سنل)."),
    ("كيمياء", "الجدول الدوري", "العدد الذري", 2024, "mcq",
     "كم عدد الإلكترونات في ذرة الهيدروجين المتعادلة؟",
     ["0", "1", "2", "3"], 1,
     "ذرة الهيدروجين المتعادلة تحتوي بروتوناً واحداً وإلكتروناً واحداً."),
    ("كيمياء", "الكهروكيمياء", "الأكسدة", 2022, "mcq",
     "ماذا يحدث للذرة التي تتأكسد؟",
     ["تكتسب إلكترونات", "تفقد إلكترونات", "تكتسب بروتونات", "لا يتغير عددها الإلكتروني"], 1,
     "الأكسدة هي فقدان الإلكترونات (LEO: Lose Electrons Oxidation)."),
    ("كيمياء", "الروابط", "الرابطة الأيونية", 2023, "short_answer",
     "ما اسم الرابطة التي تنشأ بين فلز ولا فلز عبر انتقال الإلكترونات؟",
     None, "الرابطة الأيونية",
     "تنتقل الإلكترونات من الفلز إلى اللافلز فيتكون أيون موجب وأيون سالب يجذب بعضهما."),
    ("أحياء", "الخلية", "العضيات", 2024, "mcq",
     "أي عضية تُعدّ مركز إنتاج الطاقة في الخلية؟",
     ["النواة", "الميتوكندريا", "الرايبوسوم", "الفجوة العصارية"], 1,
     "الميتوكندريا تنتج ATP عبر التنفس الخلوي، لذلك تسمى بيت الطاقة في الخلية."),
    ("أحياء", "الوراثة", "مندل", 2023, "true_false",
     "الصفة السائدة تظهر عند وجود أليل سائد واحد على الأقل.",
     None, True,
     "الوصف: الأليل السائد (A) يغطي الأليل المتنحي (a)، فالصفة السائدة تظهر بالتركيب AA أو Aa."),
    ("أحياء", "المناعة", "الأجسام المضادة", 2022, "short_answer",
     "ما اسم الخلايا التي تنتج الأجسام المضادة؟",
     None, "الخلايا البلازمية",
     "الخلايا اللمفية البائية المنشطة تتمايز إلى خلايا بلازمية تفرز الأجسام المضادة."),
]


def seed_users(session) -> User | None:
    admin = None
    for username, email, full_name, role in DEMO_USERS:
        user = session.query(User).filter(User.username == username).first()
        if user is None:
            user = User(
                username=username,
                email=email,
                password_hash=hash_password(DEMO_PASSWORD),
                full_name=full_name,
                role=role,
            )
            session.add(user)
            session.flush()
            print(f"[+] user {username} ({role})")
        if role == "admin":
            admin = user
    session.commit()
    return admin


def seed_questions(session, admin: User) -> None:
    existing = {
        (question.subject, question.question_text)
        for question in session.query(Question).all()
    }
    created = 0
    for subject, chapter, topic, year, qtype, text, options, correct, explanation in DEMO_QUESTIONS:
        if (subject, text) in existing:
            continue
        session.add(Question(
            subject=subject,
            grade_level="السادس الإعدادي",
            branch="علمي",
            chapter=chapter,
            topic=topic,
            source="ministry",
            year=year,
            difficulty="medium",
            question_type=qtype,
            question_text=text,
            options=options,
            correct_answer=correct,
            explanation=explanation,
            status="approved",
            created_by=admin.id,
            reviewed_by=admin.id,
        ))
        created += 1
    session.commit()
    print(f"[+] {created} question(s) seeded (already-approved)")


def main() -> None:
    init_db()
    session = SessionLocal()
    try:
        admin = seed_users(session)
        if admin is not None:
            seed_questions(session, admin)
    finally:
        session.close()
    print("\nDemo accounts (password: secret123):")
    for username, _email, _name, role in DEMO_USERS:
        print(f"  - {username} ({role})")


if __name__ == "__main__":
    main()
