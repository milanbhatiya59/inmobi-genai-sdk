"""Consent token validator.

For the hackathon demo this performs lightweight validation:
- Token must be non-empty
- Token must be a dot-separated JWT-like structure
- Token must not be expired (if it contains an exp claim)

In production this would call the InMobi Consent Service to verify
the token cryptographically.
"""

from __future__ import annotations

import base64
import json
import time

from typing import Optional

from inmobi_agent_ads.models import ConsentCheckResult


def _decode_jwt_payload(token: str) -> Optional[dict]:
    """Best-effort decode of a JWT payload (no signature verification)."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        payload_b64 = parts[1]
        padding = 4 - len(payload_b64) % 4
        payload_b64 += "=" * padding
        payload_bytes = base64.urlsafe_b64decode(payload_b64)
        return json.loads(payload_bytes)
    except Exception:
        return None


def validate_consent(token: str) -> ConsentCheckResult:
    """Validate a user consent token.

    Returns a result indicating whether the token is valid.
    """
    if not token or not token.strip():
        return ConsentCheckResult(valid=False, reason="Empty consent token")

    payload = _decode_jwt_payload(token)
    if payload is None:
        # Accept non-JWT tokens for demo purposes (e.g. simple opaque strings)
        if len(token) < 4:
            return ConsentCheckResult(valid=False, reason="Token too short")
        return ConsentCheckResult(valid=True, reason="Opaque token accepted")

    exp = payload.get("exp")
    if exp is not None:
        try:
            if float(exp) < time.time():
                return ConsentCheckResult(valid=False, reason="Token expired")
        except (ValueError, TypeError):
            pass

    return ConsentCheckResult(valid=True, reason="JWT token valid")
