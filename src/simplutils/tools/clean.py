"""Clean text, especially before chunking and embedding it for RAG. Runs offline, standard library only.

    clean(text)                                  # tidy whitespace and invisible characters
    clean(text, preset="rag")                    # also repair PDF / web extraction noise
    clean(text, remove="email,phone,card")       # also delete those things
    clean(text, words="confidential,draft")      # also delete those words / phrases

Fenced code blocks (```) keep their layout. PII detection is the same heuristic engine as
``pii-redact``: it catches common formats but is not a guarantee.
"""
from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from typing import Callable, Iterable, List, Literal, Optional, Set, Tuple

from ..registry import ToolError, tool
from .pii import KINDS, detect

G = "Text"

# ---------------------------------------------------------------- what can be removed
_SECRETS = {"private-key", "aws-key", "github-token", "slack-token", "google-api-key", "jwt",
            "bearer-token", "url-password", "password"}
_ALIASES = {
    "emails": "email", "phones": "phone", "mobile": "phone", "card": "credit-card",
    "cards": "credit-card", "cardnumber": "credit-card", "card-number": "credit-card",
    "ip": "ip-address", "urls": "url", "link": "url", "links": "url", "numbers": "number",
    "emojis": "emoji", "punct": "punctuation", "secret": "secrets",
}
_OTHER = ["url", "number", "emoji", "punctuation", "html", "markdown"]
REMOVABLE = sorted(set(KINDS) | set(_OTHER) | {"pii", "secrets"})

# ---------------------------------------------------------------- formatting steps per preset
_PRESETS = {
    "none": set(),
    "normal": {"unicode", "spaces"},
    "rag": {"unicode", "spaces", "html", "pages", "headers", "hyphens", "unwrap", "quotes"},
}
STEPS = sorted(_PRESETS["rag"])

# Plane-16 private-use characters mark things that later steps must not touch.
_GONE = "\U00100000"  # something was removed here
_KEEP = 0x100100      # + n -> n-th replacement string
_CODE = 0x108000      # + n -> n-th fenced code block
_RESERVED = re.compile("[\U00100000-\U0010FFFD]")
_CODE_CHAR = re.compile("[\U00108000-\U0010FFFD]")

_FENCE = re.compile(r"^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.M | re.S)
_URL = re.compile(r"(?:\b(?:https?|ftp)://|\bwww\.)[^\s<>\"'\U00100000-\U0010FFFD]+", re.I)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_EMOJI_BASE = "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u231A\u231B\u23E9-\u23FA]"
_EMOJI = re.compile(
    f"{_EMOJI_BASE}(?:[\uFE0F\u20E3\U0001F3FB-\U0001F3FF\U000E0020-\U000E007F]|\u200D{_EMOJI_BASE})*")

_TAGS = (
    "a|abbr|article|aside|b|blockquote|body|br|button|caption|cite|code|col|colgroup|dd|del|details|div|dl|"
    "dt|em|fieldset|figcaption|figure|footer|form|h[1-6]|head|header|hr|html|i|iframe|img|input|ins|label|"
    "legend|li|link|main|mark|meta|nav|noscript|ol|option|p|pre|q|s|script|section|select|small|span|strike|"
    "strong|style|sub|summary|sup|svg|table|tbody|td|textarea|tfoot|th|thead|title|tr|u|ul|video"
)
_BLOCK_TAGS = ("address|article|aside|blockquote|br|caption|dd|details|div|dl|dt|figcaption|figure|footer|"
               "h[1-6]|header|hr|li|main|nav|ol|p|pre|section|summary|table|tbody|tfoot|thead|tr|ul")
_ATTRS = r"""(?:\s(?:"[^"]*"|'[^']*'|[^'"<>])*)?"""
_HTML_HIDDEN = re.compile(r"<!--.*?-->|<(script|style|noscript|svg|head)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_HTML_BLOCK = re.compile(rf"</?(?:{_BLOCK_TAGS}){_ATTRS}/?>", re.I)
_HTML_CELL = re.compile(r"</t[dh]\s*>(?=\s*<t[dh])", re.I)
_HTML_TAG = re.compile(rf"<!DOCTYPE[^>]*>|</?(?:{_TAGS}){_ATTRS}/?>", re.I)
_LOOKS_HTML = re.compile(rf"</(?:{_TAGS})\s*>|<br\s*/?>|<!DOCTYPE html", re.I)

_PAGE_MARK = re.compile(r"^--- page \d+ ---$", re.M)  # what `pdf-text` writes between pages
_PAGE_NUMBER = re.compile(r"(?i)^\s*(?:page\s+\d+(?:\s*(?:of|/)\s*\d+)?|\d+\s+of\s+\d+|[-–—]\s*\d+\s*[-–—])\s*$")
_RULE_LINE = re.compile(r"^\s*([-=_*~#•·.])(?:[ \t]*\1){3,}\s*$")
_HYPHEN_BREAK = re.compile(r"(?<!\S)(\S*[^\W\d_])-\n[ \t]*(?=[a-zß-öø-ÿ])")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+•‣◦▪]\s|\d{1,3}[.)]\s|[A-Za-z][.)]\s)")
_NO_JOIN_AFTER = re.compile(r"""[.!?:;…。！？]["'”’)\]]*$""")
_QUOTES = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "“": '"', "”": '"', "„": '"', "‟": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "−": "-",
})
# Zero-width space, word joiner, BOM, direction marks. U+200C/U+200D stay: Indic scripts and emoji need them.
_INVISIBLE = re.compile("[\u200B\u200E\u200F\u202A-\u202E\u2060-\u2064\u2066-\u2069\uFEFF\u00AD]")
_CONTROL = re.compile("[\x00-\x08\x0B\x0E-\x1F\x7F-\x9F]")


# ---------------------------------------------------------------- option parsing
def _items(value: object) -> List[str]:
    """Accept "a, b" (command line) or ["a", "b"] (Python)."""
    if not value:
        return []
    parts: Iterable[object] = value.split(",") if isinstance(value, str) else value  # type: ignore[assignment]
    return [str(p).strip() for p in parts if str(p).strip()]


def _parse_remove(value: object) -> Set[str]:
    out: Set[str] = set()
    for raw in _items(value):
        name = raw.lower().replace("_", "-")
        name = _ALIASES.get(name, name)
        if name not in REMOVABLE:
            raise ToolError(f"cannot remove '{raw}'. Choose from: {', '.join(REMOVABLE)}")
        if name == "pii":
            out.update(KINDS)
        elif name == "secrets":
            out.update(_SECRETS)
        else:
            out.add(name)
    return out


def _parse_steps(preset: str, skip: object) -> Set[str]:
    if preset not in _PRESETS:
        raise ToolError(f"unknown preset '{preset}'. Choose from: {', '.join(_PRESETS)}")
    skipped = {s.lower() for s in _items(skip)}
    bad = skipped - set(STEPS)
    if bad:
        raise ToolError(f"unknown step(s) to skip: {', '.join(sorted(bad))}. Choose from: {', '.join(STEPS)}")
    return _PRESETS[preset] - skipped


# ---------------------------------------------------------------- formatting
def _strip_html(text: str) -> str:
    text = _HTML_HIDDEN.sub(" ", text)
    text = _HTML_CELL.sub(" | ", text)
    text = _HTML_BLOCK.sub("\n", text)
    return html.unescape(_HTML_TAG.sub("", text))


def _strip_markdown(text: str) -> str:
    text = re.sub(r"!?\[([^\[\]\n]*)\]\([^()\n]*\)", r"\1", text)          # links and images -> their text
    text = re.sub(r"(?m)^[ \t]{0,3}(?:#{1,6}[ \t]+|>[ \t]?)", "", text)   # headings, quotes
    text = re.sub(r"(\*\*|__|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<!\w)_(?=[^\s_])([^_\n]+?)(?<=[^\s_])_(?!\w)", r"\1", text)  # leaves snake_case alone
    return re.sub(r"`([^`\n]+)`", r"\1", text)


def _split_pages(text: str) -> List[str]:
    return re.split(r"\f", _PAGE_MARK.sub("\f", text))


def _clean_pages(text: str, numbers: bool, headers: bool) -> str:
    """Drop page markers, page numbers and lines repeated at the top/bottom of most pages."""
    pages = [p.strip("\n").split("\n") for p in _split_pages(text) if p.strip()]
    paged = len(pages) > 1

    def edges(lines: List[str]) -> List[int]:
        filled = [i for i, line in enumerate(lines) if line.strip()]
        return filled[:2] + filled[-2:]

    def key(line: str) -> str:
        return re.sub(r"\d+", "#", " ".join(line.split()).lower())

    repeated: Set[str] = set()
    if headers and len(pages) >= 3:
        seen: Counter = Counter()
        for lines in pages:
            if sum(1 for line in lines if line.strip()) > 4:  # tiny pages: every line is an "edge"
                seen.update({key(lines[i]) for i in edges(lines)})
        need = max(3, -(-len(pages) * 3 // 5))  # at least 60% of pages
        repeated = {k for k, n in seen.items() if n >= need}

    out = []
    for lines in pages:
        edge = set(edges(lines))
        kept = []
        for i, line in enumerate(lines):
            if i in edge and key(line) in repeated:
                continue
            if numbers and (_PAGE_NUMBER.match(line) or _RULE_LINE.match(line)
                            or (paged and i in edge and re.match(r"^\s*\d{1,4}\s*$", line))):
                continue
            kept.append(line)
        out.append("\n".join(kept))
    return "\n\n".join(out)


def _join_hyphen(m: "re.Match[str]") -> str:
    # "exam-\nple" -> "example", but "state-of-\nthe-art" keeps its hyphen
    return m.group(1) + ("-" if "-" in m.group(1) else "")


def _is_block(line: str) -> bool:
    """Headings, tables and code: never merged with a neighbouring line."""
    s = line.strip()
    return s.startswith(("#", "|", ">")) or "\t" in s or s.count("|") >= 2 or bool(_CODE_CHAR.search(s))


def _unwrap(text: str) -> str:
    """Join hard-wrapped lines back into paragraphs (PDF and e-mail text)."""
    out: List[str] = []
    last = ""  # the previous *original* line: its length tells whether it was wrapped
    for line in text.split("\n"):
        s = line.strip()
        if (s and last and not _is_block(last) and not _is_block(line) and not _LIST_ITEM.match(line)
                and not _NO_JOIN_AFTER.search(last) and (len(last) >= 40 or s[0].islower())):
            out[-1] = out[-1].rstrip() + " " + s
        else:
            out.append(line)
        last = s
    return "\n".join(out)


def _tidy_spaces(text: str, keep_indent: bool) -> str:
    lines = []
    for line in text.split("\n"):
        body = line.lstrip(" \t")
        indent = line[: len(line) - len(body)] if keep_indent or _LIST_ITEM.match(line) else ""
        body = re.sub(r"[^\S\n\t]{2,}|[^\S\n\t ]", " ", body).rstrip()
        lines.append(indent + body if body else "")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# ---------------------------------------------------------------- removal
class _Marks:
    """Swap removed things for private marker characters, restored at the very end."""

    def __init__(self, replace_with: str, labels: bool) -> None:
        self.replace_with, self.labels = replace_with, labels
        self.values: List[str] = []

    def mark(self, label: str) -> str:
        value = self.replace_with or (f"[{label.upper()}]" if self.labels else "")
        if not value:
            return _GONE
        if value not in self.values:
            self.values.append(value)
        return chr(_KEEP + self.values.index(value))

    def restore(self, text: str) -> str:
        def close_gap(m: "re.Match[str]") -> str:
            before = text[m.start() - 1] if m.start() else "\n"
            after = text[m.end()] if m.end() < len(text) else "\n"
            if before == "\n":
                return m.group(0)[: m.group(0).index(_GONE)]  # keep indentation
            if after == "\n" or after in ",.;:!?)]}":
                return ""
            return " " if m.group(0).strip(_GONE) else ""

        text = re.sub(f"(?<![ \t])[ \t]*(?:{_GONE}[ \t]*)+", close_gap, text)
        for i, value in enumerate(self.values):
            text = text.replace(chr(_KEEP + i), value)
        return text


def _is_word_char(c: str) -> bool:
    # \w misses combining marks (Tamil, Hindi, ...), so check the Unicode category instead
    return c == "_" or (c != "" and unicodedata.category(c)[0] in "LNM")


def _remove_words(text: str, words: List[str], marks: _Marks) -> str:
    """Delete whole words / phrases, ignoring case."""
    alternatives = "|".join(
        r"\s+".join(map(re.escape, w.split())) for w in sorted(words, key=len, reverse=True))

    def swap(m: "re.Match[str]") -> str:
        before = text[m.start() - 1] if m.start() else ""
        after = text[m.end()] if m.end() < len(text) else ""
        value = m.group(0)
        if (_is_word_char(value[0]) and _is_word_char(before)) or (_is_word_char(value[-1]) and _is_word_char(after)):
            return value  # part of a longer word
        return marks.mark("word")

    return re.sub(alternatives, swap, text, flags=re.I)


def _remove(text: str, remove: Set[str], words: List[str], marks: _Marks) -> str:
    if "url" in remove:
        def url(m: "re.Match[str]") -> str:
            link = m.group(0).rstrip(".,;:!?)]}")
            return marks.mark("url") + m.group(0)[len(link):]

        text = _URL.sub(url, text)
    kinds = remove & set(KINDS)
    if kinds:
        out, pos = [], 0
        for f in detect(text, kinds):
            out += [text[pos:f.start], marks.mark(f.kind)]
            pos = f.end
        text = "".join(out) + text[pos:]
    if words:
        text = _remove_words(text, words, marks)
    return text


def _extras(text: str, remove: Set[str], lowercase: bool, marks: _Marks) -> str:
    if "number" in remove:
        mark = marks.mark("number")
        text = _NUMBER.sub(lambda _: mark, text)
    if "emoji" in remove:
        text = _EMOJI.sub(_GONE, text)
    if "punctuation" in remove:
        text = "".join(_GONE if unicodedata.category(c)[0] == "P" else c for c in text)
    return text.lower() if lowercase else text


def _dedupe(text: str) -> str:
    """Drop repeated paragraphs and immediately repeated lines (case and spacing ignored)."""
    seen: Set[str] = set()
    out = []
    for para in re.split(r"\n\s*\n", text):
        lines: List[str] = []
        for line in para.split("\n"):
            if not lines or " ".join(line.split()).lower() != " ".join(lines[-1].split()).lower():
                lines.append(line)
        key = " ".join(" ".join(lines).split()).lower()
        if key not in seen:
            seen.add(key)
            out.append("\n".join(lines))
    return "\n\n".join(out)


def _protect_code(text: str) -> Tuple[str, Callable[..., str]]:
    """Swap fenced code blocks for markers. restore(text, fix) puts them back, passed through `fix`."""
    blocks: List[str] = []

    def stash(m: "re.Match[str]") -> str:
        blocks.append(m.group(0))
        return chr(_CODE + len(blocks) - 1)

    def restore(t: str, fix: Callable[[str], str] = str) -> str:
        return _CODE_CHAR.sub(lambda m: fix(blocks[ord(m.group(0)) - _CODE]), t)

    return _FENCE.sub(stash, text), restore


# ---------------------------------------------------------------- the tool
@tool("clean", "Clean Text", G)
def clean(text: str, preset: Literal["normal", "rag", "none"] = "normal", remove: str = "", words: str = "",
          replace_with: str = "", labels: bool = False, lowercase: bool = False, one_line: bool = False,
          dedupe: bool = False, skip: str = "") -> str:
    """Clean text for RAG/LLMs: fix spacing and PDF/HTML noise, remove emails, phones, cards, URLs or words.

    preset: "normal" tidies spacing and invisible characters; "rag" also strips HTML, page
    numbers, repeated headers/footers and re-joins wrapped lines; "none" leaves layout alone.
    remove / words / skip take "a,b" or ["a", "b"].
    """
    steps = _parse_steps(preset, skip)
    remove_set = _parse_remove(remove)
    word_list = _items(words)
    marks = _Marks(replace_with, labels)

    text = _RESERVED.sub("", text).replace("\r\n", "\n").replace("\r", "\n")

    # 1. layout repair (code blocks are set aside)
    text, restore_code = _protect_code(text)
    if "html" in remove_set or ("html" in steps and _LOOKS_HTML.search(text)):
        text = _strip_html(text).replace("\r", "\n")
        text = _RESERVED.sub(lambda m: m.group(0) if _CODE_CHAR.match(m.group(0)) else "", text)
    if "unicode" in steps:
        text = unicodedata.normalize("NFKC" if preset == "rag" else "NFC", text)
        text = re.sub("\u00AD\n[ \t]*", "", text)  # soft hyphen at a line break
        text = _CONTROL.sub("", _INVISIBLE.sub("", text)).replace("\u2028", "\n").replace("\u2029", "\n\n")
    if steps & {"pages", "headers"}:
        text = _clean_pages(text, "pages" in steps, "headers" in steps)
    if "quotes" in steps:
        text = text.translate(_QUOTES)
    if "hyphens" in steps:
        text = _HYPHEN_BREAK.sub(_join_hyphen, text)
    if "unwrap" in steps:
        text = _unwrap(text)
    if "markdown" in remove_set:
        text = _strip_markdown(text)
    text = restore_code(text)
    if "markdown" in remove_set:
        text = re.sub(r"(?m)^[ \t]*(?:```|~~~)[^\n]*(?:\n|$)", "", text)  # keep the code, drop the fences

    # 2. removal (also inside code blocks: a secret is a secret)
    text = _remove(text, remove_set, word_list, marks)

    # 3. final polish (code blocks set aside again)
    text, restore_code = _protect_code(text)
    text = _extras(text, remove_set, lowercase, marks)
    text = marks.restore(text)
    if "spaces" in steps:
        text = _tidy_spaces(text, keep_indent=preset != "rag")
    if dedupe:
        text = _dedupe(text)
    text = restore_code(text, marks.restore)  # removals inside code blocks
    return " ".join(text.split()) if one_line else text
