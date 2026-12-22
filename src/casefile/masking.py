"""Replace card numbers with keyed tokens before text leaves the machine."""

import hashlib
import hmac
import os
import secrets

# Without CASEFILE_MASK_KEY, tokens are stable only within one process.
_FALLBACK = secrets.token_bytes(32)


def card_token(card_number: str, key: bytes | None = None) -> str:
    key = key or os.environ.get("CASEFILE_MASK_KEY", "").encode() or _FALLBACK
    digest = hmac.new(key, card_number.encode(), hashlib.sha256).hexdigest()
    return f"card_{digest[:12]}"
