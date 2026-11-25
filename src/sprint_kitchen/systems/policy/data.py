"""Policy system: our rules and tone, as short documents. Simple keyword search, no vector database."""

import re
from pathlib import Path

DOCS = Path(__file__).parent / "docs"


def sections() -> list[dict]:
    """Every '## ' section of every document, with its document title."""
    out = []
    for path in sorted(DOCS.glob("*.md")):
        text = path.read_text()
        title = text.splitlines()[0].lstrip("# ").strip()
        for block in re.split(r"\n(?=## )", text)[1:]:
            heading, _, body = block.partition("\n")
            out.append({"doc": path.stem, "title": title, "heading": heading.lstrip("# ").strip(), "text": body.strip()})
    return out


def search(query: str, limit: int = 3) -> list[dict]:
    words = {w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2}
    scored = []
    for s in sections():
        haystack = f"{s['heading']} {s['text']}".lower()
        score = sum(haystack.count(w) for w in words)
        if score:
            scored.append((score, s))
    scored.sort(key=lambda pair: -pair[0])
    return [s for _, s in scored[:limit]]


def document(name: str) -> str:
    return (DOCS / f"{name}.md").read_text()
