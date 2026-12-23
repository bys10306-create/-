"""Extract text from the ministry book PDFs in C:\\6 into the grader curriculum.

Files that are scans (no extractable text) are reported and kept, never deleted.
"""
import json
import os

CURRICULUM_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "curriculum"
)
SOURCE_DIR = r"C:\6"
REPORT = os.path.join(CURRICULUM_DIR, "extraction_report.json")


def extract(path: str) -> str:
    import pdfplumber

    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return "\n\n".join(pages)


def main() -> None:
    os.makedirs(CURRICULUM_DIR, exist_ok=True)
    report = []
    for name in sorted(os.listdir(SOURCE_DIR)):
        if not name.lower().endswith(".pdf"):
            continue
        path = os.path.join(SOURCE_DIR, name)
        try:
            text = extract(path)
        except Exception as exc:  # noqa: BLE001 - one bad book must not stop the rest
            report.append({"file": name, "status": "error", "error": str(exc)[:300]})
            print("error", name)
            continue
        chars = len(text.strip())
        entry = {"file": name, "chars": chars}
        if chars < 1000:
            # مسح ضوئي بلا طبقة نصية: لا يُحذف لأن نصه الوحيد هو الصورة.
            entry["status"] = "scanned_or_empty"
        else:
            out = os.path.join(CURRICULUM_DIR, os.path.splitext(name)[0] + ".txt")
            with open(out, "w", encoding="utf-8") as handle:
                handle.write(text)
            entry["status"] = "ok"
            entry["output"] = os.path.basename(out)
            entry["first_line"] = next(
                (line.strip() for line in text.splitlines() if line.strip()), ""
            )[:120]
        report.append(entry)
        print(entry["status"], name, chars)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print("report ->", REPORT)


if __name__ == "__main__":
    main()
