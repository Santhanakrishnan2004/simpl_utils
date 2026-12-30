import difflib
import json
from collections import Counter
from typing import Any, List, Set

from ..registry import ToolError, tool
from ..textio import decode_text

G = "Compare"


def _two(files: List[bytes]) -> List[str]:
    if len(files) != 2:
        raise ToolError("give exactly two files: first the 'before', then the 'after'")
    out = []
    for f in files:
        try:
            out.append(decode_text(f))  # handles BOM / UTF-16
        except ToolError:
            out.append(f.decode("utf-8", errors="replace"))  # diff stays usable on odd encodings
    return out


@tool("diff", "Text Diff", G)
def text_diff(files: List[bytes], context: int = 3, ignore_whitespace: bool = False, ignore_case: bool = False,
              ignore_blank_lines: bool = False, summary: bool = False) -> str:
    """Compare two text files and show a unified diff (first file = before, second = after)."""
    a, b = _two(files)
    if context < 0:
        raise ToolError("context cannot be negative")
    la, lb = a.splitlines(), b.splitlines()
    if ignore_whitespace:
        la, lb = [" ".join(x.split()) for x in la], [" ".join(x.split()) for x in lb]
    if ignore_case:
        la, lb = [x.lower() for x in la], [x.lower() for x in lb]
    if ignore_blank_lines:
        la, lb = [x for x in la if x.strip()], [x for x in lb if x.strip()]
    out = list(difflib.unified_diff(la, lb, "before", "after", n=context, lineterm=""))
    if summary and out:
        body = out[2:]  # skip the two file header lines
        return (f"added: {sum(x.startswith('+') for x in body)}\n"
                f"removed: {sum(x.startswith('-') for x in body)}")
    return "\n".join(out) if out else "No differences."


def _short(v: Any) -> str:
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 80 else s[:77] + "..."


def _canon(v: Any, skip: Set[str]) -> str:
    """A comparable form of a value that ignores list order and skipped keys."""
    if isinstance(v, dict):
        return "{" + ",".join(f"{json.dumps(k)}:{_canon(v[k], skip)}" for k in sorted(v) if k not in skip) + "}"
    if isinstance(v, list):
        return "[" + ",".join(sorted(_canon(x, skip) for x in v)) + "]"
    return json.dumps(v)


def _walk(a: Any, b: Any, path: str, out: List[str], skip: Set[str], any_order: bool) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            p = f"{path}.{k}" if path else str(k)
            if k in skip:
                continue
            if k not in b:
                out.append(f"- {p}: {_short(a[k])}")
            elif k not in a:
                out.append(f"+ {p}: {_short(b[k])}")
            else:
                _walk(a[k], b[k], p, out, skip, any_order)
    elif isinstance(a, list) and isinstance(b, list) and any_order:
        ka, kb = [_canon(x, skip) for x in a], [_canon(x, skip) for x in b]
        for sign, items, keys, other in (("-", a, ka, Counter(kb)), ("+", b, kb, Counter(ka))):
            for i, (item, key) in enumerate(zip(items, keys)):
                if other[key] > 0:
                    other[key] -= 1
                else:
                    out.append(f"{sign} {path}[{i}]: {_short(item)}")
    elif isinstance(a, list) and isinstance(b, list):
        for i in range(max(len(a), len(b))):
            p = f"{path}[{i}]"
            if i >= len(b):
                out.append(f"- {p}: {_short(a[i])}")
            elif i >= len(a):
                out.append(f"+ {p}: {_short(b[i])}")
            else:
                _walk(a[i], b[i], p, out, skip, any_order)
    elif a != b or type(a) is not type(b):
        out.append(f"~ {path or '(root)'}: {_short(a)} -> {_short(b)}")


@tool("json-diff", "JSON Diff", G)
def json_diff(files: List[bytes], ignore: str = "", ignore_order: bool = False, summary: bool = False) -> str:
    """Compare two JSON files structurally (+ added, - removed, ~ changed). First = before, second = after.

    ignore: comma list of key names to skip (e.g. "updated_at,id"). ignore_order: list order doesn't matter.
    """
    a, b = _two(files)
    try:
        ja, jb = json.loads(a), json.loads(b)
    except json.JSONDecodeError as e:
        raise ToolError(f"invalid JSON: {e}")
    out: List[str] = []
    _walk(ja, jb, "", out, {k.strip() for k in ignore.split(",") if k.strip()}, ignore_order)
    if summary and out:
        return "\n".join(f"{label}: {sum(x.startswith(sign) for x in out)}"
                         for sign, label in (("+", "added"), ("-", "removed"), ("~", "changed")))
    return "\n".join(out) if out else "No differences."
