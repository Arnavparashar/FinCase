"""Replace card numbers with keyed tokens before text leaves the machine."""

import hashlib
import hmac
import os
import secrets

# Without CASEFILE_MASK_KEY, tokens are stable only within one process.
_KEY = os.environ.get("CASEFILE_MASK_KEY", "").encode() or secrets.token_bytes(32)


def card_token(card_number: str, key: bytes = _KEY) -> str:
    digest = hmac.new(key, card_number.encode(), hashlib.sha256).hexdigest()
    return f"card_{digest[:12]}"
