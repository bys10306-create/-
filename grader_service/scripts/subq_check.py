"""First SubQ Savant request: confirms the API key, endpoint and model work.

The key is read from .env (SUBQ_API_KEY) and never printed.
Run from D:\\المصحح:
    .venv\\Scripts\\python.exe scripts\\subq_check.py
"""
import os

from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def main() -> None:
    api_key = os.getenv("SUBQ_API_KEY", "")
    if not api_key:
        raise SystemExit("SUBQ_API_KEY is not set in .env")
    client = OpenAI(
        api_key=api_key,
        base_url=os.getenv("SUBQ_BASE_URL", "https://api.subq.ai/v1"),
    )
    model = os.getenv("SUBQ_MODEL", "subq-savant-latest")
    try:
        response = client.responses.create(
            model=model,
            input="عرّف نفسك بجملة واحدة قصيرة.",
        )
    except Exception as exc:  # noqa: BLE001 - نعرض سبب الفشل بدقة
        raise SystemExit(f"SubQ request failed: {type(exc).__name__}: {str(exc)[:500]}")
    print(response.output_text)


if __name__ == "__main__":
    main()
