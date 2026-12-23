"""OCR scanned ministry books with the local Windows OCR engine.

Free and offline: no AI quota is consumed. Pages are rendered with pypdfium2,
read with winocr (Arabic or English engine), and saved as curriculum/<n>.txt.
"""
import json
import os

import pypdfium2 as pdfium
import winocr

# (book number, OCR language). 2 = biology (Arabic), 8/9 = English books.
BOOKS = [(8, "en-US"), (9, "en-US")]
CURRICULUM = r"D:\المصحح\curriculum"
REPORT = os.path.join(CURRICULUM, "ocr_report.json")


def _line_texts(result) -> list:
    """Line texts in logical order: Windows OCR returns RTL words visually reversed."""
    lines = result["lines"] if isinstance(result, dict) else result.lines
    out = []
    for line in lines:
        words = line["words"] if isinstance(line, dict) else line.words
        texts = [w["text"] if isinstance(w, dict) else w.text for w in words]
        out.append(" ".join(reversed(texts)))
    return out


def main() -> None:
    report = []
    for number, language in BOOKS:
        path = rf"C:\6\{number}.pdf"
        doc = pdfium.PdfDocument(path)
        page_count = len(doc)
        pages = []
        for index in range(page_count):
            bitmap = doc[index].render(scale=200 / 72)  # ~200 DPI
            image = bitmap.to_pil().convert("RGB")
            try:
                text = "\n".join(_line_texts(winocr.recognize_pil_sync(image, language)))
            except Exception as exc:  # noqa: BLE001 - one bad page must not stop the book
                text = f"[OCR error: {str(exc)[:120]}]"
            pages.append(f"=== page {index + 1} ===\n{text}")
            if (index + 1) % 20 == 0:
                print(f"book {number}: {index + 1}/{page_count}", flush=True)
        doc.close()
        out_path = os.path.join(CURRICULUM, f"{number}.txt")
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write("\n\n".join(pages))
        chars = sum(len(page) for page in pages)
        report.append({"book": number, "language": language, "pages": page_count, "chars": chars})
        print(f"done book {number}: {page_count} pages, {chars} chars", flush=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
