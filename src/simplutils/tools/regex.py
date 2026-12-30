import json
import re
from typing import Literal

from ..registry import ToolError, tool

G = "Text"
MAX_MATCHES = 200


def _compile(pattern: str, ignore_case: bool, multiline: bool, dotall: bool):
    flags = (re.I if ignore_case else 0) | (re.M if multiline else 0) | (re.S if dotall else 0)
    try:
        return re.compile(pattern, flags)
    except re.error as e:
        raise ToolError(f"invalid regex: {e}")


@tool("regex-test", "Regex Tester", G)
def regex_test(text: str, pattern: str, ignore_case: bool = False, multiline: bool = False, dotall: bool = False,
               show: Literal["report", "matches", "json"] = "report", limit: int = 0) -> str:
    """Find all matches of a regex: a report, just the matched text, or JSON with groups."""
    if limit < 0:
        raise ToolError("limit cannot be negative")
    rx = _compile(pattern, ignore_case, multiline, dotall)
    matches = list(rx.finditer(text))
    if show == "matches":
        return "\n".join(m.group(0) for m in matches[:limit or None])
    if show == "json":
        return json.dumps([{"match": m.group(0), "start": m.start(), "end": m.end(), "groups": list(m.groups()),
                            "named": m.groupdict()} for m in matches[:limit or None]], indent=2, ensure_ascii=False)
    if not matches:
        return "No matches."
    top = limit or MAX_MATCHES
    lines = [f"{len(matches)} match{'es' if len(matches) != 1 else ''}"]
    for i, m in enumerate(matches[:top], 1):
        lines.append(f"#{i}  [{m.start()}:{m.end()}]  {m.group(0)!r}")
        for n, g in enumerate(m.groups(), 1):
            lines.append(f"      group {n}: {g!r}")
        for name, g in m.groupdict().items():
            lines.append(f"      <{name}>: {g!r}")
    if len(matches) > top:
        lines.append(f"... {len(matches) - top} more not shown")
    return "\n".join(lines)


@tool("regex-replace", "Regex Replace", G)
def regex_replace(text: str, pattern: str, replacement: str, ignore_case: bool = False,
                  multiline: bool = False, dotall: bool = False, count: int = 0) -> str:
    r"""Replace regex matches. In the replacement use \1, \2 or \g<name> for capture groups."""
    rx = _compile(pattern, ignore_case, multiline, dotall)
    try:
        return rx.sub(replacement, text, count=max(count, 0))
    except (re.error, IndexError) as e:
        raise ToolError(f"invalid replacement: {e}")
