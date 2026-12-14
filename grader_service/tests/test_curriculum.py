"""اختبارات الاسترجاع المنهجي وإدخاله في خطوة التصحيح فقط."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import config, curriculum, grader, llm  # noqa: E402
from app.schemas import Line, QuestionSpec, Word  # noqa: E402


def write_book(directory, name: str, text: str) -> None:
    with open(os.path.join(directory, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def test_retrieve_returns_the_relevant_chunk(tmp_path):
    write_book(tmp_path, "physics.txt", "قانون أوم: فرق الجهد يساوي التيار مضروباً في المقاومة. V = I × R")
    write_book(tmp_path, "chemistry.txt", "الأكسدة هي فقدان الإلكترونات، والاختزال اكتسابها.")
    hits = curriculum.retrieve("ما نص قانون أوم؟", directory=str(tmp_path))
    assert hits, "expected at least one hit"
    assert "أوم" in hits[0]["text"]
    assert hits[0]["source"] == "physics.txt"


def test_retrieve_normalizes_arabic(tmp_path):
    write_book(tmp_path, "a.txt", "الطاقة الحركية تساوي نصف الكتلة في مربع السرعة")
    hits = curriculum.retrieve("الطاقه الحركيه", directory=str(tmp_path))
    assert hits and "الحركية" in hits[0]["text"]


def test_empty_curriculum_is_safe(tmp_path):
    assert curriculum.retrieve("أي سؤال", directory=str(tmp_path)) == []


def _question() -> QuestionSpec:
    return QuestionSpec(
        id="q1", text="ما هو مشتق x^2؟", subject="math", model_answer="2x",
        rubric=[{"id": "c1", "description": "النتيجة صحيحة", "max_points": 2}],
    )


def _lines() -> list[Line]:
    return [Line(page=1, line_no=1, words=[Word(text="2x", confidence=0.95, source="read")])]


def test_grade_prompt_contains_curriculum_excerpts(tmp_path, monkeypatch):
    write_book(tmp_path, "math.txt", "قاعدة القوة: مشتق x^n هو n مضروبة في x^(n-1)")
    monkeypatch.setattr(config, "CURRICULUM_DIR", str(tmp_path))
    prompts = []

    def fake_ask(content, max_tokens=4000, system=None):
        prompts.append(content[-1]["text"])
        return json.dumps({"criteria": [
            {"id": "c1", "score": 2, "justification": "ok", "evidence": "2x"}],
            "feedback": "جيد"}, ensure_ascii=False)

    monkeypatch.setattr(llm, "ask", fake_ask)
    grader.grade_question(_question(), _lines())
    assert "قاعدة القوة" in prompts[-1]
    assert "مقتطفات من المنهج الدراسي" in prompts[-1]


def test_grade_prompt_without_curriculum(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CURRICULUM_DIR", str(tmp_path))
    monkeypatch.setattr(config, "GRADE_VERIFY", False)
    prompts = []

    def fake_ask(content, max_tokens=4000, system=None):
        prompts.append(content[-1]["text"])
        return json.dumps({"criteria": [], "feedback": ""}, ensure_ascii=False)

    monkeypatch.setattr(llm, "ask", fake_ask)
    grader.grade_question(_question(), _lines())
    assert "(غير متوفر)" in prompts[-1]


def test_curriculum_never_reaches_reading_step(tmp_path, monkeypatch):
    write_book(tmp_path, "math.txt", "إجابة سرية: مشتق x^2 هو 2x")
    monkeypatch.setattr(config, "CURRICULUM_DIR", str(tmp_path))
    read_prompts = []

    def fake_ask(content, max_tokens=4000, system=None):
        read_prompts.append(content[-1]["text"])
        return json.dumps({"lines": []}, ensure_ascii=False)

    monkeypatch.setattr(llm, "ask", fake_ask)
    grader.reader.read_pages([_png()])
    assert all("إجابة سرية" not in prompt for prompt in read_prompts)


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(buffer, "PNG")
    return buffer.getvalue()
