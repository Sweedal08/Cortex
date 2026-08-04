"""PDF text extraction — mirrors the old lib/pdf.ts."""

from io import BytesIO

from pypdf import PdfReader


def parse_pdf(data: bytes) -> dict:
    reader = PdfReader(BytesIO(data))
    pages = len(reader.pages)
    parts: list[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            parts.append(text)
    return {"text": "\n\n".join(parts), "pages": pages}
