import base64
import hashlib
import hmac
from typing import Literal

from ..registry import tool

G = "Hashing"
Algo = Literal["sha256", "sha512", "sha1", "md5", "sha224", "sha384", "sha3_256", "sha3_512", "blake2b", "blake2s"]
Digest = Literal["hex", "base64"]


def _finish(raw: bytes, encoding: str, upper: bool, verify: str) -> str:
    out = raw.hex() if encoding == "hex" else base64.b64encode(raw).decode()
    if verify:
        expected = verify.strip()
        if encoding == "hex":
            expected = expected.lower()
        return "match" if hmac.compare_digest(out.encode(), expected.encode("utf-8")) else "no match"
    return out.upper() if upper and encoding == "hex" else out


@tool("hash", "Hash", G)
def hash_text(text: str, algo: Algo = "sha256", encoding: Digest = "hex", upper: bool = False,
              verify: str = "") -> str:
    """Compute a hash digest of the text, or check it against an expected digest (verify)."""
    return _finish(hashlib.new(algo, text.encode("utf-8")).digest(), encoding, upper, verify)


@tool("hmac", "HMAC", G)
def hmac_text(text: str, key: str, algo: Algo = "sha256", encoding: Digest = "hex", upper: bool = False,
              verify: str = "") -> str:
    """Compute an HMAC of the text with a secret key, or check it against a signature (verify)."""
    raw = hmac.new(key.encode("utf-8"), text.encode("utf-8"), algo).digest()
    return _finish(raw, encoding, upper, verify)
