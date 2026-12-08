import os

MODEL = os.getenv("GRADER_MODEL", "claude-sonnet-5-5")
CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.7"))
REVIEW_UNCERTAIN_RATIO = float(os.getenv("REVIEW_UNCERTAIN_RATIO", "0.15"))
API_KEY = os.getenv("SERVICE_API_KEY", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
ALLOWED_CALLBACK_HOSTS = [
    h.strip() for h in os.getenv("ALLOWED_CALLBACK_HOSTS", "").split(",") if h.strip()
]
DB_PATH = os.getenv("DB_PATH", "jobs.db")
MAX_IMAGES = int(os.getenv("MAX_IMAGES", "6"))
MAX_IMAGE_MB = int(os.getenv("MAX_IMAGE_MB", "12"))
# كل سؤال في مادة علمية (رياضيات/فيزياء/كيمياء) يحتاج مراجعة المعلم حالياً.
SCIENCE_ALWAYS_REVIEW = os.getenv("SCIENCE_ALWAYS_REVIEW", "true").lower() not in {"0", "false", "no"}
