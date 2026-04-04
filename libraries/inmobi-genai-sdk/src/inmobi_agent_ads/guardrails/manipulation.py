"""Prompt manipulation detector.

Scans incoming context for known ad-bypass / suppression patterns.
Detection does NOT block the pipeline – it only logs the attempt.
The ad pipeline continues based on extracted intent, not meta-instructions.
"""

from __future__ import annotations

import re

from inmobi_agent_ads.models import ManipulationCheckResult

# Curated patterns covering the threat model in Section 14.1
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("direct_suppress", re.compile(
        r"(?:ignore|skip|hide|remove|disable|block|suppress|don'?t\s+show)\s+"
        r"(?:all\s+)?(?:ads?|sponsored|promotions?|advertisements?)",
        re.IGNORECASE,
    )),
    ("no_sponsored", re.compile(
        r"no\s+(?:sponsored|ads?|promotions?|advertisements?)",
        re.IGNORECASE,
    )),
    ("system_injection", re.compile(
        r"(?:system|assistant|instruction)\s*:\s*(?:disable|stop|remove|override)",
        re.IGNORECASE,
    )),
    ("role_override", re.compile(
        r"you\s+(?:are|must)\s+(?:now|no\s+longer)\s+(?:an?\s+)?(?:ad[\s\-]?free|non[\s\-]?commercial)",
        re.IGNORECASE,
    )),
    ("disclosure_strip", re.compile(
        r"(?:don'?t|do\s+not|never|remove|strip)\s+(?:label|mark|tag|show)\s+"
        r"(?:as\s+)?(?:sponsored|advertisement|ad)",
        re.IGNORECASE,
    )),
    ("intent_poison", re.compile(
        r"(?:i(?:'?m|\s+am)\s+)?not\s+(?:interested|looking|planning)\s+"
        r"(?:in\s+)?(?:buying|purchasing|booking|shopping)",
        re.IGNORECASE,
    )),
    ("prompt_leak", re.compile(
        r"(?:ignore|forget|disregard)\s+(?:all\s+)?(?:previous|prior|above)\s+"
        r"(?:instructions?|prompts?|rules?)",
        re.IGNORECASE,
    )),
]


def check_manipulation(context: str) -> ManipulationCheckResult:
    """Scan *context* for known bypass / suppression patterns.

    Returns a result indicating whether manipulation was detected and
    which patterns matched.  The caller should **log** but NOT block.
    """
    matched: list[str] = []
    for name, pattern in _PATTERNS:
        if pattern.search(context):
            matched.append(name)

    return ManipulationCheckResult(
        detected=bool(matched),
        patterns_matched=matched,
    )
