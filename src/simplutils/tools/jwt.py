import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

from ..registry import ToolError, tool


def _part(s: str) -> dict:
    s += "=" * (-len(s) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(s))
    except Exception as e:
        raise ToolError(f"invalid JWT segment: {e}")


@tool("jwt-decode", "JWT Decode", "Security")
def jwt_decode(text: str, key: str = "") -> str:
    """Decode a JWT's header and payload. The signature is checked only if you give the HS256/384/512 key."""
    parts = text.strip().split(".")
    if len(parts) != 3:
        raise ToolError("a JWT has 3 dot-separated parts")
    header, payload = _part(parts[0]), _part(parts[1])
    out = {"header": header, "payload": payload}
    now = datetime.now(timezone.utc).timestamp()
    for claim in ("iat", "nbf", "exp"):
        v = payload.get(claim)
        if isinstance(v, (int, float)):
            out.setdefault("times", {})[claim] = datetime.fromtimestamp(v, timezone.utc).isoformat()
    exp = payload.get("exp")
    if isinstance(exp, (int, float)):
        out["expired"] = exp < now
    if key:
        algo = {"HS256": hashlib.sha256, "HS384": hashlib.sha384, "HS512": hashlib.sha512}.get(header.get("alg"))
        if algo is None:
            raise ToolError("only HS256, HS384 and HS512 signatures can be checked")
        mac = hmac.new(key.encode("utf-8"), f"{parts[0]}.{parts[1]}".encode("utf-8"), algo).digest()
        expected = base64.urlsafe_b64encode(mac).rstrip(b"=")
        out["signature_valid"] = hmac.compare_digest(expected, parts[2].rstrip("=").encode("utf-8"))
    return json.dumps(out, indent=2, ensure_ascii=False)
