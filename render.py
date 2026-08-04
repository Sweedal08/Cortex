"""Server-side markdown rendering for saved assistant messages.

Mirrors what static/app.js does client-side (marked gfm + citation buttons),
so history messages are pre-rendered in Python instead of the browser.
"""

import re

import markdown as md

_CITE_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_PRE_RE = re.compile(r"<pre[\s\S]*?</pre>", re.IGNORECASE)
_PLACEHOLDER_RE = re.compile(r"\u0000PRE(\d+)\u0000")


def _citation_button(n: int) -> str:
    return (
        '<button type="button" title="Citation '
        + str(n)
        + '" data-cite="'
        + str(n)
        + '" class="mx-0.5 inline-flex -translate-y-[1px] cursor-pointer items-center justify-center '
        'rounded-full brand-gradient px-1 text-[10px] font-bold leading-[14px] text-white '
        'shadow-sm transition hover:scale-110">'
        + str(n)
        + "</button>"
    )


def render_markdown(content: str, citations: list[dict] | None = None) -> str:
    maxn = len(citations or [])
    try:
        html = md.markdown(content or "", extensions=["tables", "fenced_code", "sane_lists"])
    except Exception:
        return "<p>" + (content or "") + "</p>"

    pres: list[str] = []

    def _stash(m):
        pres.append(m.group(0))
        return "\u0000PRE%d\u0000" % (len(pres) - 1)

    html = _PRE_RE.sub(_stash, html)
    html = re.sub(
        r"<a href=",
        '<a target="_blank" rel="noreferrer noopener" href=',
        html,
        flags=re.IGNORECASE,
    )

    def _cite(m):
        nums = []
        for part in m.group(1).split(","):
            part = part.strip()
            if part.isdigit() and 1 <= int(part) <= maxn:
                nums.append(int(part))
        if not nums:
            return m.group(0)
        return "".join(_citation_button(n) for n in nums)

    html = _CITE_RE.sub(_cite, html)
    return _PLACEHOLDER_RE.sub(
        lambda m: pres[int(m.group(1))] if int(m.group(1)) < len(pres) else "",
        html,
    )
