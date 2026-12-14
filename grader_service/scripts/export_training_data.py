"""صدّر مهام التصحيح المكتملة من jobs.db كملف JSONL لتدريب نموذج مستقبلاً.

Usage (from D:\\المصحح):
    python scripts/export_training_data.py --db jobs.db --out training_data.jsonl
"""
import argparse
import json
import sqlite3


def main() -> None:
    parser = argparse.ArgumentParser(description="تصدير نتائج التصحيح لبيانات تدريب")
    parser.add_argument("--db", default="jobs.db")
    parser.add_argument("--out", default="training_data.jsonl")
    parser.add_argument("--review-only", action="store_true", help="صدّر فقط ما احتاج مراجعة")
    args = parser.parse_args()

    connection = sqlite3.connect(args.db)
    connection.row_factory = sqlite3.Row
    exported = 0
    with open(args.out, "w", encoding="utf-8") as out:
        for row in connection.execute(
            "SELECT result FROM jobs WHERE status='done' AND result IS NOT NULL"
        ):
            try:
                result = json.loads(row["result"])
            except ValueError:
                continue
            if result.get("kind") != "grade":
                continue
            if args.review_only and not result.get("requires_review"):
                continue
            record = {
                "external_id": result.get("external_id"),
                "transcript": result.get("transcript_text"),
                "questions": [
                    {
                        "question_id": q.get("question_id"),
                        "subject": q.get("subject"),
                        "answer": q.get("answer_text"),
                        "feedback": q.get("feedback"),
                        "requires_review": q.get("requires_review"),
                        "criteria": [
                            {
                                "id": c.get("id"),
                                "score": c.get("score"),
                                "max_points": c.get("max_points"),
                                "justification": c.get("justification"),
                                "evidence": c.get("evidence"),
                            }
                            for c in q.get("criteria", [])
                        ],
                    }
                    for q in result.get("questions", [])
                ],
                "total_score": result.get("total_score"),
                "max_score": result.get("max_score"),
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            exported += 1
    connection.close()
    print(f"exported {exported} records -> {args.out}")


if __name__ == "__main__":
    main()
