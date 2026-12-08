"""تجربة محلية بدون سيرفر:
python -m scripts.try_local paper.jpg [page2.jpg] --question "..." --rubric rubric.json [--model-answer "..."] [--out result.json]
python -m scripts.try_local paper.jpg --questions questions.json [--subject physics] [--out result.json]

rubric.json مثال: [{"id":"c1","description":"يذكر ...","max_points":2}, ...]
"""
import argparse
import json

from app import grader
from app.schemas import GradeRequest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--question")
    ap.add_argument("--rubric")
    ap.add_argument("--questions", help="ملف JSON بقائمة الأسئلة")
    ap.add_argument("--subject", default=None)
    ap.add_argument("--language", default="ar")
    ap.add_argument("--model-answer", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    data = {"external_id": "local", "subject": a.subject, "language": a.language}
    if a.questions:
        data["questions"] = json.load(open(a.questions, encoding="utf-8"))
    else:
        if not (a.question and a.rubric):
            ap.error("أعطِ --questions، أو --question مع --rubric")
        data.update(question=a.question, model_answer=a.model_answer,
                    rubric=json.load(open(a.rubric, encoding="utf-8")))
    req = GradeRequest.model_validate(data)
    imgs = [open(p, "rb").read() for p in a.images]
    res = grader.run_pipeline(req, imgs)

    print("=== النص (~مستنتجة~  ??غير مؤكدة??) ===")
    print(res.transcript_text)
    print(f"\n=== التقسيم: {res.segmentation} ===")
    for q in res.questions:
        lines = ", ".join(f"{r['page']}:{r['line_no']}" for r in q.lines) or "—"
        print(f"\n## السؤال {q.question_id} ({q.subject or '-'}) أسطر [{lines}] — {q.total_score}/{q.max_score}")
        for c in q.criteria:
            flag = " ⚠ تعتمد على كلمات غير مؤكدة" if c.depends_on_uncertain else ""
            print(f"[{c.id}] {c.score}/{c.max_points}{flag}\n   {c.justification}")
        if q.verification:
            v = q.verification
            print(f"   تحقق: المتوقع {v.expected} | الطالب {v.student_final} | تطابق: {v.match} {v.note}")
        if q.requires_review:
            print(f"   يحتاج مراجعة: {q.review_reasons}")
    print(f"\nالمجموع: {res.total_score}/{res.max_score}")
    print(f"يحتاج مراجعة: {res.requires_review} {res.review_reasons}")
    print(f"إحصاءات: {res.stats}")
    if a.out:
        json.dump(res.model_dump(), open(a.out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
