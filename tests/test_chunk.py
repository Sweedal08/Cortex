"""Unit tests for chunk.chunk_text."""

from chunk import chunk_text


def test_empty_and_whitespace_only():
    assert chunk_text("") == []
    assert chunk_text("\n\n\n   \n") == []
    assert chunk_text("   ") == []


def test_short_text_is_single_chunk():
    assert chunk_text("Hello world, this is a test.") == ["Hello world, this is a test."]


def test_crlf_is_normalized():
    out = chunk_text("First line.\r\n\r\nSecond paragraph.")
    assert len(out) == 1
    assert "\r\n" not in out[0]
    assert "First line." in out[0]


def test_multiple_paragraphs_joined_when_small():
    text = "Para one is short.\n\nPara two is short."
    out = chunk_text(text, chunk_size=200)
    assert len(out) == 1
    assert "Para one" in out[0]
    assert "Para two" in out[0]


def test_long_paragraph_is_split_with_overlap():
    p = ("word " * 200).strip()  # ~1000 chars
    out = chunk_text(p, chunk_size=200, overlap=50)
    assert len(out) >= 3
    for c in out:
        assert len(c) <= 205
    assert len(c) > 0


def test_chunks_respect_chunk_size_boundary():
    text = "The quick brown fox jumps over the lazy dog. " * 30
    out = chunk_text(text, chunk_size=120, overlap=20)
    for c in out:
        assert len(c) <= 125


def test_min_length_filter_removes_tiny_chunks():
    assert chunk_text("a\n\nb\n\nc") == []


def test_no_collapse_of_double_newlines_beyond_two():
    text = (
        "One is a sufficiently long paragraph of text with enough words to survive the filter."
        "\n\n\n\n\n"
        "Two is another sufficiently long paragraph of text with enough words to survive."
    )
    out = chunk_text(text)
    assert len(out) == 1
    assert "\n\n\n" not in out[0]
