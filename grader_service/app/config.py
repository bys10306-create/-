import os

# ---- مزوّد الذكاء (بدل Claude) ----
# أي خدمة متوافقة مع OpenAI: llama.cpp محلي أو خدمة مجانية (Gemini/Groq/OpenRouter...).
# الافتراضي: خادم llama.cpp المحلي على المنفذ 8080 (نفس إعداد المنصة).
BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
MODEL = os.getenv("LLM_MODEL") or os.getenv("GRADER_MODEL") or "qwen2.5"
# القراءة قد تستغرق دقائق على أجهزة ضعيفة أو نماذج بطيئة.
TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "180"))

CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.7"))
REVIEW_UNCERTAIN_RATIO = float(os.getenv("REVIEW_UNCERTAIN_RATIO", "0.15"))
# ملف عتبة المراجعة المعايرة من نتائج التقييم (ينشئه scripts/evaluate_confidence.py).
CALIBRATION_PATH = os.getenv("CALIBRATION_PATH", "calibration.json")
# قراءة ثانية مستقلة للصفحات التي فيها كلمات غير واثقة: الاختلاف يعني شكاً حقيقياً.
READ_SELF_CHECK = os.getenv("READ_SELF_CHECK", "true").lower() not in {"0", "false", "no"}
# فحص اتجاه الصورة قبل القراءة: صورة معكوسة أفقياً تُقلب تلقائياً (يفعّل من .env).
READ_AUTO_ORIENT = os.getenv("READ_AUTO_ORIENT", "false").lower() in {"1", "true", "yes"}
# حد أدنى لحدّة الصورة (طاقة الحواف). أقل منه = ضبابية محتملة تُنبّه المعلم.
READ_MIN_SHARPNESS = float(os.getenv("READ_MIN_SHARPNESS", "5.0"))
# إعادة قراءة الكلمات المشكوك فيها من قصاصة مكبّرة حول موقعها.
READ_ZOOM = os.getenv("READ_ZOOM", "true").lower() not in {"0", "false", "no"}
READ_ZOOM_MAX_WORDS = int(os.getenv("READ_ZOOM_MAX_WORDS", "5"))
# أمثلة تصحيح معتمدة (few-shot) تُحمَّل من ملف JSON اختياري.
GRADING_EXAMPLES_PATH = os.getenv("GRADING_EXAMPLES_PATH", "grading_examples.json")
GRADING_EXAMPLES_MAX = int(os.getenv("GRADING_EXAMPLES_MAX", "2"))
# جولة مراجعة للدرجات الصفرية قبل تثبيتها (تقليل ظلم الطالب).
GRADE_VERIFY = os.getenv("GRADE_VERIFY", "true").lower() not in {"0", "false", "no"}
# أسعار التوكنات (دولار لكل مليون) لحساب كلفة كل مهمة؛ 0 = لا يُحسب مبلغ.
PRICE_INPUT_PER_M = float(os.getenv("PRICE_INPUT_PER_M", "0"))
PRICE_OUTPUT_PER_M = float(os.getenv("PRICE_OUTPUT_PER_M", "0"))
# تخزين استجابات النماذج محلياً: نفس الطلب لا يُدفع مرتين (مفيد للتقييم وإعادة المحاولة).
LLM_CACHE = os.getenv("LLM_CACHE", "false").lower() in {"1", "true", "yes"}
# حد الطلبات لكل عنوان IP في الدقيقة (0 = معطّل). /health مستثنى دائماً.
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))
# حد إخراج القراءة لكل استدعاء (يُضبط أقل على المزوّدات ذات سقف رموز ضيق).
READ_MAX_TOKENS = int(os.getenv("READ_MAX_TOKENS", "12000"))
# سقف إخراج عام لأي استدعاء (0 = بلا سقف). بعض الطبقات المجانية ترفض الطلب
# كلياً إن تجاوز max_tokens حدّها (مثل Groq: 1000 رمز إخراج في الدقيقة).
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "0"))
# جولة تحقق ثانية بعد القراءة: تعيد فحص الصورة وتصحح ما تراه خطأ واضحاً.
# تكلّف استدعاءً إضافياً لكل صفحة لكنها ترفع الدقة، ويمكن إيقافها بـ 0.
READ_VERIFY_PASS = os.getenv("READ_VERIFY_PASS", "true").lower() not in {"0", "false", "no"}
# قبل الإرسال: تدرج رمادي + تباين تلقائي، وتكبير الخطوط الصغيرة جداً.
READ_ENHANCE = os.getenv("READ_ENHANCE", "true").lower() not in {"0", "false", "no"}
READ_UPSCALE_MIN_HEIGHT = int(os.getenv("READ_UPSCALE_MIN_HEIGHT", "120"))
# المفتاح الذي تستخدمه المنصة عند استدعاء الخدمة (header: X-API-Key)
API_KEY = os.getenv("SERVICE_API_KEY", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
ALLOWED_CALLBACK_HOSTS = [
    h.strip() for h in os.getenv("ALLOWED_CALLBACK_HOSTS", "").split(",") if h.strip()
]
DB_PATH = os.getenv("DB_PATH", "jobs.db")
MAX_IMAGES = int(os.getenv("MAX_IMAGES", "6"))
MAX_IMAGE_MB = int(os.getenv("MAX_IMAGE_MB", "12"))
# مجلد نصوص الكتب المنهجية (txt/md) التي تُستخدم مرجعاً في التصحيح فقط.
CURRICULUM_DIR = os.getenv("CURRICULUM_DIR", "curriculum")
# كل سؤال في مادة علمية (رياضيات/فيزياء/كيمياء) يحتاج مراجعة المعلم حالياً.
SCIENCE_ALWAYS_REVIEW = os.getenv("SCIENCE_ALWAYS_REVIEW", "true").lower() not in {"0", "false", "no"}
