"""Convert curriculum PDFs into text files the grader can index.

Usage (from D:\\المصحح):
    python scripts/load_curriculum.py path\\to\\book.pdf [more.pdf ...]

Each PDF becomes curriculum/<book-name>.txt. Requires pdfplumber
(available in the academic_backend venv if this venv lacks it).
"""
import os
import sys

CURRICULUM_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "curriculum"
)


def pdf_to_text(path: str) -> str:
    try:
        import pdfplumber
    except ImportError:
        sys.exit(
            "pdfplumber غير مثبت في هذه البيئة. استخدم بيئة academic_backend "
            "أو ثبّته: pip install pdfplumber"
        )
    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return "\n\n".join(pages)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("مرر ملف PDF واحداً أو أكثر")
    os.makedirs(CURRICULUM_DIR, exist_ok=True)
    for pdf_path in sys.argv[1:]:
        name = os.path.splitext(os.path.basename(pdf_path))[0]
        out_path = os.path.join(CURRICULUM_DIR, f"{name}.txt")
        text = pdf_to_text(pdf_path)
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text)
        print(f"[+] {pdf_path} -> {out_path} ({len(text)} chars)")


if __name__ == "__main__":
    main()
