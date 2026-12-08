"""
التحقق من الجواب النهائي في الأسئلة العلمية.

النموذج يستخرج الجواب النهائي كما كتبه الطالب فقط، والمقارنة بالمتوقع تتم هنا بالكود.
answer_tolerance سماحية مطلقة بنفس وحدة expected_answer.
"""
import re
from typing import Optional

from .schemas import QuestionSpec, Verification

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_NUM = r"[-−+]?\d+(?:\.\d+)?"
_SCI = re.compile(rf"({_NUM})\s*(?:[×xX*]\s*10\s*\^\s*\(?\s*([-−+]?\d+)\s*\)?|[eE]([-+]?\d+))")
_PLAIN = re.compile(_NUM)
_FRACTION = re.compile(rf"^\s*({_NUM})\s*/\s*({_NUM})\s*$")


def normalize(text: str) -> str:
    t = (text or "").translate(_DIGITS)
    t = t.replace("٫", ".").replace("٬", "").replace("−", "-")
    # فاصلة عشرية أوروبية "9,8" تصبح "9.8"، وفاصل الآلاف "1,000" يُحذف.
    t = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", t)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t.strip()


def parse_number(text: str) -> Optional[float]:
    """أول عدد في النص: يدعم الأرقام العربية، 9.8×10^3، 1e-3، والكسر البسيط 3/4."""
    t = normalize(text)
    if not t:
        return None
    m = _FRACTION.match(t)
    if m and float(m.group(2)) != 0:
        return float(m.group(1)) / float(m.group(2))
    m = _SCI.search(t)
    if m:
        exp = m.group(2) or m.group(3)
        return float(m.group(1)) * 10 ** int(exp.replace("−", "-"))
    m = _PLAIN.search(t)
    return float(m.group(0)) if m else None


def final_value(text: str) -> str:
    """ما بعد آخر "=": في "v2 = 30 m/s" الجواب 30 وليس 2 من اسم المتغير."""
    t = (text or "").replace("＝", "=")
    tail = t.rsplit("=", 1)[-1].strip()
    return tail or t


def _norm_text(t: str) -> str:
    t = normalize(t).lower()
    t = re.sub(r"[ً-ْ]", "", t)          # التشكيل
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[\s.,;:!?،؛]+", " ", t).strip()


def check(q: QuestionSpec, student_final: Optional[str]) -> Optional[Verification]:
    if not q.expected_answer:
        return None
    expected = q.expected_answer
    student = (student_final or "").strip() or None
    exp_num = parse_number(expected)

    if exp_num is not None:
        tol = q.answer_tolerance if q.answer_tolerance is not None else 0.0
        got = parse_number(final_value(student)) if student else None
        if got is None:
            return Verification(method="numeric", expected=expected, student_final=student,
                                tolerance=tol, match=None,
                                note="لم يُعثر على جواب نهائي رقمي في إجابة الطالب")
        # هامش صغير لأخطاء التمثيل العشري.
        ok = abs(got - exp_num) <= tol + 1e-9 * max(1.0, abs(exp_num))
        return Verification(method="numeric", expected=expected, student_final=student,
                            tolerance=tol, match=ok,
                            note="" if ok else f"الفرق {abs(got - exp_num):g} أكبر من السماحية")

    if not student:
        return Verification(method="text", expected=expected, student_final=None, match=None,
                            note="لم يُعثر على جواب نهائي في إجابة الطالب")
    exp_t = _norm_text(expected)
    ok = exp_t in (_norm_text(student), _norm_text(final_value(student)))
    return Verification(method="text", expected=expected, student_final=student, match=ok,
                        note="" if ok else "الجواب النهائي يختلف نصياً عن المتوقع")
