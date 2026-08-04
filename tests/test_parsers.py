"""Tests for parsers: docx, pdf, url (network mocked)."""

from io import BytesIO

import httpx
import pytest
import respx
from docx import Document
from pypdf import PdfWriter
from pypdf.errors import PdfReadError

from parsers.docx import parse_docx
from parsers.pdf import parse_pdf
from parsers.url import _get_title, fetch_url_content

ARTICLE_HTML = """<!DOCTYPE html>
<html><head><title>Test Article Title</title></head>
<body>
<article>
  <h1>Hello</h1>
  <p>This is the main article body text with useful content for extraction.</p>
</article>
</body></html>"""


# --- docx ----------------------------------------------------------------- #
def test_parse_docx_extracts_paragraphs():
    doc = Document()
    doc.add_paragraph("First heading paragraph")
    doc.add_paragraph("Second body paragraph")
    buf = BytesIO()
    doc.save(buf)
    out = parse_docx(buf.getvalue())
    assert out["pages"] == 1
    assert "First heading paragraph" in out["text"]
    assert "Second body paragraph" in out["text"]


# --- pdf ------------------------------------------------------------------ #
def test_parse_pdf_blank_page():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = BytesIO()
    writer.write(buf)
    out = parse_pdf(buf.getvalue())
    assert out["pages"] == 1
    assert out["text"] == ""


def test_parse_pdf_invalid_bytes_raises():
    with pytest.raises(PdfReadError):
        parse_pdf(b"this is definitely not a pdf")


# --- url ------------------------------------------------------------------ #
@respx.mock
def test_fetch_url_content_extracts_article():
    respx.get("https://example.com/article").mock(
        return_value=httpx.Response(
            200, text=ARTICLE_HTML, headers={"content-type": "text/html"}
        )
    )
    out = fetch_url_content("https://example.com/article")
    assert out["title"] == "Test Article Title"
    assert "main article body" in out["text"]
    assert out["final_url"] == "https://example.com/article"


@respx.mock
def test_fetch_url_content_non_200_raises():
    respx.get("https://example.com/bad").mock(return_value=httpx.Response(404, text="nope"))
    with pytest.raises(RuntimeError):
        fetch_url_content("https://example.com/bad")


@respx.mock
def test_fetch_url_content_rejects_binary_content_type():
    respx.get("https://example.com/file.pdf").mock(
        return_value=httpx.Response(200, content=b"%PDF-binary", headers={"content-type": "application/pdf"})
    )
    with pytest.raises(RuntimeError):
        fetch_url_content("https://example.com/file.pdf")


def test_get_title_from_title_tag():
    title = _get_title(ARTICLE_HTML, "https://example.com", "")
    assert title == "Test Article Title"


def test_get_title_falls_back_to_url():
    assert _get_title("<html></html>", "https://example.com/x", "") == "https://example.com/x"
