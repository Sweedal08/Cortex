"""DOCX text extraction — mirrors the old lib/docx.ts."""

from io import BytesIO

from docx import Document


def parse_docx(data: bytes) -> dict:
    doc = Document(BytesIO(data))
    text = "\n\n".join(p.text for p in doc.paragraphs if p.text and p.text.strip())
    return {"text": text, "pages": 1}
