from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

Subject = Literal["arabic", "english", "math", "physics", "chemistry"]
SCIENCE_SUBJECTS = {"math", "physics", "chemistry"}
MAX_QUESTIONS = 30


class RubricCriterion(BaseModel):
    id: str
    description: str
    max_points: float = Field(gt=0)


class QuestionSpec(BaseModel):
    id: str = Field(min_length=1, max_length=64, description="معرّف السؤال في المنصة")
    text: str
    subject: Optional[Subject] = None
    model_answer: Optional[str] = Field(
        default=None,
        description="تُستخدم في التصحيح فقط، ولا تُمرَّر أبداً لخطوات القراءة وحل الغموض والتقسيم",
    )
    expected_answer: Optional[str] = Field(
        default=None, description="الجواب النهائي المتوقع (للأسئلة العلمية)، يُقارن بالكود"
    )
    answer_tolerance: Optional[float] = Field(
        default=None, ge=0, description="سماحية مطلقة بنفس وحدة expected_answer"
    )
    rubric: list[RubricCriterion] = Field(min_length=1)


class GradeRequest(BaseModel):
    external_id: str = Field(description="معرّف التسليم في المنصة")
    subject: Optional[Subject] = None
    # الصيغة الجديدة: عدة أسئلة في ورقة واحدة.
    questions: list[QuestionSpec] = []
    # الصيغة القديمة (سؤال واحد) ما زالت مقبولة وتتحوّل إلى questions.
    question: Optional[str] = None
    model_answer: Optional[str] = Field(
        default=None,
        description="تُستخدم في التصحيح فقط، ولا تُمرَّر أبداً لخطوتي القراءة وحل الغموض",
    )
    rubric: list[RubricCriterion] = []
    language: str = "ar"
    callback_url: Optional[str] = None
    confidence_threshold: Optional[float] = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def _normalize(self):
        if not self.questions:
            if not self.question or not self.rubric:
                raise ValueError("أرسل questions، أو question مع rubric")
            self.questions = [QuestionSpec(
                id="q1", text=self.question, subject=self.subject,
                model_answer=self.model_answer, rubric=self.rubric)]
        if len(self.questions) > MAX_QUESTIONS:
            raise ValueError(f"الحد الأقصى {MAX_QUESTIONS} سؤالاً")
        ids = [q.id for q in self.questions]
        if len(set(ids)) != len(ids):
            raise ValueError("معرّفات الأسئلة يجب أن تكون فريدة")
        for q in self.questions:
            if q.subject is None:
                q.subject = self.subject
        return self


class Word(BaseModel):
    text: str
    confidence: float
    source: Literal["read", "inferred", "needs_review"]
    original_read: Optional[str] = None
    alternatives: list[str] = []
    inference_reason: Optional[str] = None
    # إحداثيات الكلمة في الصورة [ymin, xmin, ymax, xmax] على مقياس 0-1000.
    box: Optional[list[float]] = None


class Line(BaseModel):
    page: int = 1
    line_no: int
    words: list[Word]
    question_id: Optional[str] = None


class CriterionResult(BaseModel):
    id: str
    score: float
    max_points: float
    justification: str
    evidence: str = ""
    depends_on_uncertain: bool = False


class Verification(BaseModel):
    method: Literal["numeric", "text", "none"]
    expected: Optional[str] = None
    student_final: Optional[str] = None
    tolerance: Optional[float] = None
    match: Optional[bool] = None
    note: str = ""


class QuestionResult(BaseModel):
    question_id: str
    subject: Optional[str] = None
    lines: list[dict] = Field(default_factory=list, description="[{page, line_no}] أسطر هذا السؤال")
    answer_text: str = ""
    criteria: list[CriterionResult]
    total_score: float
    max_score: float
    feedback: str = ""
    requires_review: bool
    review_reasons: list[str]
    verification: Optional[Verification] = None


class GradeResult(BaseModel):
    external_id: str
    transcript: list[Line]
    transcript_text: str
    questions: list[QuestionResult] = []
    # الحقول التالية ملخّص للتوافق مع العملاء القدامى.
    criteria: list[CriterionResult]
    total_score: float
    max_score: float
    feedback: str
    requires_review: bool
    review_reasons: list[str]
    segmentation: str = "single"
    stats: dict


class RegradeRequest(BaseModel):
    """إعادة تصحيح سؤال واحد من نص محفوظ (بعد نقل أسطر مثلاً). لا صور."""

    external_id: str
    question: QuestionSpec
    lines: list[Line] = []
    language: str = "ar"
    callback_url: Optional[str] = None
