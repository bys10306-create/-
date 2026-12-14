"""معايرة الثقة: تحويل ثقة النموذج إلى عتبة مراجعة مبنية على قياس فعلي.

ثقة النموذج رقم من تقديره، وليست احتمالاً حقيقياً للصواب. بعد تقييم عينات
حقيقية (eval_hw.py) نحسب دقة الكلمات في كل نطاق ثقة، ثم نختار عتبة المراجعة
كأدنى ثقة يكون أداء الكلمات فوقها مقبولاً. العتبة تُحفظ في calibration.json
ويقرأها المصحح تلقائياً بدل رقم تخميني ثابت.
"""
import json
import os

from . import config

# نطاقات الثقة التي نجمع فيها الإحصاءات.
BUCKETS = [(0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]


def bucket_accuracy(pairs: list) -> dict:
    """pairs: [(confidence, correct)] -> {bucket: {n, accuracy}}."""
    report = {}
    for low, high in BUCKETS:
        label = f"{low:.1f}-{min(high, 1.0):.1f}"
        items = [bool(ok) for conf, ok in pairs if low <= float(conf) < high]
        report[label] = {
            "n": len(items),
            "accuracy": round(sum(items) / len(items), 3) if items else None,
        }
    return report


def recommend_threshold(pairs: list, target: float = 0.9, min_samples: int = 5):
    """أدنى عتبة تجعل دقة الكلمات فوقها >= target. None إذا البيانات قليلة."""
    if len(pairs) < min_samples:
        return None
    for low, _high in BUCKETS:
        above = [bool(ok) for conf, ok in pairs if float(conf) >= low]
        if len(above) >= min_samples and sum(above) / len(above) >= target:
            return round(low, 2)
    return 1.0


def load(path: str | None = None):
    path = path or config.CALIBRATION_PATH
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def threshold(default: float = 0.7) -> float:
    """العتبة المعايرة إن وُجدت، وإلا الافتراضية."""
    data = load()
    if data and isinstance(data.get("threshold"), (int, float)):
        return float(data["threshold"])
    return default
