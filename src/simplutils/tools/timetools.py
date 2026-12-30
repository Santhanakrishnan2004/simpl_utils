import re
from datetime import datetime, timedelta, timezone

from ..registry import ToolError, tool

G = "Time"


def _zone(tz: str):
    """'' / utc, 'local', an offset like +05:30, or a name like Asia/Kolkata."""
    name = tz.strip()
    if name.lower() in ("", "utc", "z"):
        return timezone.utc
    if name.lower() == "local":
        return None  # astimezone(None) means the machine's zone
    m = re.fullmatch(r"([+-])(\d{1,2}):?(\d{2})?", name)
    if m:
        delta = timedelta(hours=int(m[2]), minutes=int(m[3] or 0))
        if delta < timedelta(hours=24):
            return timezone(-delta if m[1] == "-" else delta)
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        raise ToolError(f"unknown time zone '{tz}'. Use utc, local, +05:30 or a name like Asia/Kolkata "
                        "(on Windows, names need: pip install tzdata)")


def _show(dt: datetime, fmt: str) -> str:
    try:
        return dt.strftime(fmt) if fmt else dt.isoformat()
    except ValueError as e:
        raise ToolError(f"invalid format: {e}")


@tool("ts-to-date", "Timestamp → Date", G)
def ts_to_date(text: str, tz: str = "", fmt: str = "") -> str:
    """Convert a Unix timestamp (seconds or milliseconds) to a date, in any time zone and format."""
    try:
        n = float(text.strip())
    except ValueError:
        raise ToolError("not a number")
    if abs(n) > 1e11:  # looks like milliseconds
        n /= 1000
    try:
        dt = datetime.fromtimestamp(n, timezone.utc)
    except (OverflowError, OSError, ValueError):
        raise ToolError("timestamp out of range")
    if tz or fmt:
        return _show(dt.astimezone(_zone(tz)), fmt)
    return f"UTC:   {dt.isoformat()}\nLocal: {dt.astimezone().isoformat()}"


@tool("date-to-ts", "Date → Timestamp", G)
def date_to_ts(text: str, tz: str = "") -> str:
    """Convert an ISO date/time (e.g. 2026-01-31 14:30) to a Unix timestamp. Naive = UTC, or `tz`."""
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ToolError("use ISO format, e.g. 2026-01-31T14:30:00")
    if dt.tzinfo is None:
        zone = _zone(tz)
        dt = dt.astimezone() if zone is None else dt.replace(tzinfo=zone)
    s = dt.timestamp()
    return f"seconds: {int(s)}\nmilliseconds: {int(s * 1000)}"


@tool("now", "Current Time", G)
def now(tz: str = "", fmt: str = "") -> str:
    """Show the current time as ISO and Unix timestamp, or in a chosen zone and format."""
    n = datetime.now(timezone.utc)
    if tz or fmt:
        return _show(n.astimezone(_zone(tz)), fmt)
    return f"UTC:  {n.isoformat()}\nUnix: {int(n.timestamp())}"
