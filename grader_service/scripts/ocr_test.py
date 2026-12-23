"""OCR test: render page 1 of a scanned book and read it with Windows Arabic OCR."""
import json
import sys

import pypdfium2 as pdfium
import winocr

PDF = r"C:\6\2.pdf"
OUT = r"D:\المصحح\curriculum\ocr_test.json"

doc = pdfium.PdfDocument(PDF)
page = doc[0]
bitmap = page.render(scale=200 / 72)  # ~200 DPI
image = bitmap.to_pil().convert("RGB")
doc.close()

result = winocr.recognize_pil_sync(image, "ar-SA")
text = result.text if hasattr(result, "text") else str(result)
with open(OUT, "w", encoding="utf-8") as handle:
    json.dump({"chars": len(text), "text": text[:1500]}, handle, ensure_ascii=False, indent=2)
print("chars:", len(text))
