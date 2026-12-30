import json

from ..registry import ToolError, tool

G = "JSON"


def _load(text: str, from_lines: bool = False):
    try:
        if from_lines:
            return [json.loads(line) for line in text.split("\n") if line.strip()]
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ToolError(f"invalid JSON: {e}")


@tool("json-format", "JSON Format", G)
def json_format(text: str, indent: int = 2, sort_keys: bool = False, from_lines: bool = False,
                ascii_only: bool = False) -> str:
    """Validate and pretty-print JSON (from_lines reads JSON Lines into an array)."""
    return json.dumps(_load(text, from_lines), indent=indent, sort_keys=sort_keys, ensure_ascii=ascii_only)


@tool("json-minify", "JSON Minify", G)
def json_minify(text: str, sort_keys: bool = False, from_lines: bool = False, to_lines: bool = False,
                ascii_only: bool = False) -> str:
    """Validate and compact JSON onto one line (to_lines writes an array as JSON Lines)."""
    data = _load(text, from_lines)
    items = data if to_lines and isinstance(data, list) else [data]
    return "\n".join(json.dumps(x, separators=(",", ":"), sort_keys=sort_keys, ensure_ascii=ascii_only)
                     for x in items)
