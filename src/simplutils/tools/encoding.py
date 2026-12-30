import base64
import binascii
import html
import re
import urllib.parse

from ..registry import ToolError, tool

G = "Encoding"


def wrap_lines(s: str, width: int) -> str:
    if width < 0:
        raise ToolError("wrap cannot be negative")
    return "\n".join(s[i:i + width] for i in range(0, len(s), width)) if width else s


@tool("b64-encode", "Base64 Encode", G)
def b64_encode(text: str, urlsafe: bool = False, no_padding: bool = False, wrap: int = 0) -> str:
    """Encode text as Base64. Optionally drop the = padding or wrap lines (e.g. 76 for e-mail)."""
    raw = text.encode("utf-8")
    out = (base64.urlsafe_b64encode(raw) if urlsafe else base64.b64encode(raw)).decode()
    if no_padding:
        out = out.rstrip("=")
    return wrap_lines(out, wrap)


@tool("b64-decode", "Base64 Decode", G)
def b64_decode(text: str, urlsafe: bool = False) -> str:
    """Decode Base64 text (padding optional)."""
    s = "".join(text.split())
    s += "=" * (-len(s) % 4)
    try:
        raw = base64.urlsafe_b64decode(s) if urlsafe else base64.b64decode(s, validate=True)
        return raw.decode("utf-8")
    except (binascii.Error, ValueError) as e:
        raise ToolError(f"invalid Base64 (try the urlsafe option?): {e}")


@tool("url-encode", "URL Encode", G)
def url_encode(text: str, plus: bool = False, safe: str = "") -> str:
    """Percent-encode text for use in a URL. `safe` lists characters to leave alone, e.g. "/:"."""
    return urllib.parse.quote_plus(text, safe=safe) if plus else urllib.parse.quote(text, safe=safe)


@tool("url-decode", "URL Decode", G)
def url_decode(text: str, plus: bool = False) -> str:
    """Decode percent-encoded text."""
    return urllib.parse.unquote_plus(text) if plus else urllib.parse.unquote(text)


@tool("hex-encode", "Hex Encode", G)
def hex_encode(text: str, upper: bool = False, sep: str = "") -> str:
    """Convert text to hexadecimal, optionally upper case or with a separator between bytes."""
    out = text.encode("utf-8").hex()
    if upper:
        out = out.upper()
    return sep.join(out[i:i + 2] for i in range(0, len(out), 2)) if sep else out


@tool("hex-decode", "Hex Decode", G)
def hex_decode(text: str) -> str:
    """Convert hexadecimal back to text (spaces, ':' '-' ',' separators and 0x prefixes are ignored)."""
    try:
        return bytes.fromhex(re.sub(r"0[xX]|[\s:,-]", "", text)).decode("utf-8")
    except ValueError as e:
        raise ToolError(f"invalid hex: {e}")


@tool("html-escape", "HTML Escape", G)
def html_escape(text: str, ascii_only: bool = False) -> str:
    """Escape &, <, > and quotes as HTML entities (ascii_only also turns é, emoji etc. into &#...;)."""
    out = html.escape(text)
    return out.encode("ascii", "xmlcharrefreplace").decode("ascii") if ascii_only else out


@tool("html-unescape", "HTML Unescape", G)
def html_unescape(text: str) -> str:
    """Turn HTML entities back into characters."""
    return html.unescape(text)
