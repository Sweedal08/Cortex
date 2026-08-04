"""Text chunking — mirrors the old lib/chunk.ts exactly."""

import re


def chunk_text(text: str, chunk_size: int = 1100, overlap: int = 200) -> list[str]:
    clean = text.replace("\r\n", "\n")
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    if not clean:
        return []

    paragraphs = [
        re.sub(r"\s+", " ", p).strip()
        for p in re.split(r"\n\s*\n", clean)
        if p.strip()
    ]

    chunks: list[str] = []
    current = ""

    for p in paragraphs:
        length = (len(current) + 1 if current else 0) + len(p)
        if length <= chunk_size:
            current = f"{current}\n{p}" if current else p
            continue
        if current:
            chunks.append(current)
        if len(p) > chunk_size:
            s = p
            while len(s) > chunk_size:
                space = s.rfind(" ", 0, chunk_size)
                boundary = space if space > chunk_size * 0.6 else chunk_size
                chunks.append(s[:boundary].strip())
                s = s[max(0, boundary - overlap) :].strip()
            current = s
        else:
            current = p

    if current:
        chunks.append(current)

    return [c for c in chunks if len(c) >= 20]
