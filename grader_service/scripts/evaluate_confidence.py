"""احسب عتبة المراجعة من نتائج التقييم الفعلية واكتب calibration.json.

Usage (from D:\\المصحح):
    python scripts/evaluate_confidence.py --cache D:\\محرك\\grader-tests\\eval_cache
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import calibration  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="معايرة عتبة الثقة من نتائج eval_hw")
    parser.add_argument("--cache", default="eval_cache", help="مجلد نتائج eval_hw المحفوظة")
    parser.add_argument("--out", default="calibration.json")
    parser.add_argument("--target", type=float, default=0.9, help="دقة الكلمات المستهدفة فوق العتبة")
    args = parser.parse_args()

    pairs = []
    for name in sorted(os.listdir(args.cache)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(args.cache, name), encoding="utf-8") as handle:
            data = json.load(handle)
        for pair in data.get("word_pairs", []):
            pairs.append((float(pair["confidence"]), bool(pair["correct"])))

    if not pairs:
        sys.exit("لا توجد بيانات كلمات محفوظة: شغّل eval_hw.py أولاً")

    report = {
        "threshold": calibration.recommend_threshold(pairs, target=args.target),
        "target_accuracy": args.target,
        "samples": len(pairs),
        "buckets": calibration.bucket_accuracy(pairs),
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
