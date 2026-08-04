"""Tests for server-side markdown rendering (render.render_markdown)."""

from render import render_markdown

CITES = [{"label": 1, "title": "A"}, {"label": 2, "title": "B"}]


def test_plain_paragraph():
    assert "<p>Hello world</p>" in render_markdown("Hello world")


def test_links_get_target_blank():
    html = render_markdown("[link](https://example.com)")
    assert 'target="_blank"' in html


def test_headings_and_bold():
    html = render_markdown("## Title\n\nsome **bold** text")
    assert "<h2" in html
    assert "<strong>bold</strong>" in html


def test_citation_buttons_rendered():
    html = render_markdown("Claim [1] and [2, 1].", CITES)
    assert 'data-cite="1"' in html
    assert 'data-cite="2"' in html
    assert html.count("data-cite=") == 3


def test_citations_out_of_range_left_untouched():
    html = render_markdown("Claim [9].", CITES)
    assert "[9]" in html
    assert "data-cite" not in html


def test_citations_inside_code_blocks_preserved():
    html = render_markdown("```python\n# see [1]\nx = 1\n```", CITES)
    assert "x = 1" in html
    assert "data-cite" not in html


def test_tables_render():
    html = render_markdown("| A | B |\n|---|---|\n| 1 | 2 |")
    assert "<table>" in html


def test_empty_content_is_safe():
    assert render_markdown("") == "<p></p>" or render_markdown("") == ""
    assert "data-cite" not in render_markdown(None, CITES)


def test_bad_input_does_not_crash():
    html = render_markdown("this is **unclosed", CITES)
    assert html  # non-empty, no exception
