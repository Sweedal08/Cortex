"""URL fetching + Readability extraction — mirrors the old lib/url.ts."""

import html as html_module
import re

import httpx
from readability import Document as ReadabilityDoc

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


def _get_title(html: str, url: str, short_title: str) -> str:
    title = short_title
    if not title:
        try:
            from lxml import html as lxml_html

            tree = lxml_html.fromstring(html)
            nodes = tree.xpath("//title/text()")
            title = nodes[0] if nodes else ""
        except Exception:
            title = ""
    title = title or url
    return re.sub(r"\s+", " ", title).strip()[:200]


def fetch_url_content(url: str) -> dict:
    with httpx.Client(
        timeout=25.0,
        follow_redirects=True,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    ) as client:
        res = client.get(url)
        if res.status_code != 200:
            raise RuntimeError(f"Failed to fetch URL ({res.status_code}).")
        content_type = res.headers.get("content-type", "")
        if content_type and not any(
            x in content_type for x in ("text/html", "text/plain", "xhtml", "xml")
        ):
            raise RuntimeError(f"Unsupported content type: {content_type}")
        html = res.text
        final_url = str(res.url) or url

    doc = ReadabilityDoc(html, url=url)
    title = _get_title(html, url, doc.short_title())

    text = doc.summary()
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_module.unescape(text)
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    return {"title": title, "text": text, "final_url": final_url}
