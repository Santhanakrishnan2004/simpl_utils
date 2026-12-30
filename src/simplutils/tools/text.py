import re
import unicodedata
from collections import Counter
from typing import Literal

from ..registry import tool

G = "Text"
Style = Literal["snake", "camel", "pascal", "kebab", "constant", "title", "upper", "lower", "sentence", "dot", "path"]


def _words(text: str):
    text = re.sub(r"[^0-9A-Za-z]+", " ", text)
    return re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+", text)


def _convert(text: str, style: str) -> str:
    if style == "upper":
        return text.upper()
    if style == "lower":
        return text.lower()
    lo = [x.lower() for x in _words(text)]
    if style in ("snake", "kebab", "dot", "path"):
        return {"snake": "_", "kebab": "-", "dot": ".", "path": "/"}[style].join(lo)
    if style == "constant":
        return "_".join(lo).upper()
    if style == "sentence":
        return " ".join(lo).capitalize()
    if style == "pascal":
        return "".join(x.capitalize() for x in lo)
    if style == "camel":
        return (lo[0] + "".join(x.capitalize() for x in lo[1:])) if lo else ""
    return " ".join(x.capitalize() for x in lo)


@tool("case-convert", "Case Converter", G)
def case_convert(text: str, style: Style = "snake", lines: bool = False) -> str:
    """Convert text between snake, camel, pascal, kebab and other cases (lines = each line separately)."""
    if lines:
        return "\n".join(_convert(line, style) for line in text.splitlines())
    return _convert(text, style)


@tool("slugify", "Slugify", G)
def slugify(text: str, separator: str = "-", max_length: int = 0, keep_unicode: bool = False) -> str:
    """Make a URL-friendly slug (keep_unicode keeps non-Latin letters such as Tamil or Hindi)."""
    if keep_unicode:
        t = unicodedata.normalize("NFC", text).lower()
        words = "".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in t).split()
    else:
        t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
        words = re.findall(r"[a-z0-9]+", t.lower())
    slug = separator.join(words)
    if max_length > 0 and len(slug) > max_length:
        kept = slug[:max_length + len(separator)]
        cut = kept.rfind(separator) if separator else -1  # don't cut a word in half
        slug = kept[:cut] if cut > 0 else slug[:max_length]
    return slug


@tool("count", "Word & Char Count", G)
def count(text: str, detailed: bool = False, top: int = 0) -> str:
    """Count characters, words and lines; optionally more detail and the most frequent words."""
    lines = len(text.splitlines()) if text else 0
    words = text.split()
    out = [f"characters: {len(text)}", f"words: {len(words)}", f"lines: {lines}"]
    if detailed:
        stripped = (w.strip(".,;:!?\"'()[]{}").lower() for w in words)
        out += [
            f"characters without spaces: {sum(map(len, words))}",
            f"unique words: {len({w for w in stripped if w})}",
            f"sentences: {len(re.findall(r'[^.!?।\s][^.!?।]*(?:[.!?।]+|$)', text))}",
            f"paragraphs: {len([p for p in re.split(r'\n\s*\n', text) if p.strip()])}",
            f"bytes (UTF-8): {len(text.encode('utf-8'))}",
            f"estimated tokens: {-(-len(text) // 4)}",
            f"reading time: {-(-len(words) // 200)} min",
        ]
    if top > 0:
        freq = Counter(w for w in (w.strip(".,;:!?\"'()[]{}").lower() for w in words) if w)
        out.append("top words:")
        out += [f"  {w}: {n}" for w, n in freq.most_common(top)]
    return "\n".join(out)
