"""Stage 1 – Deterministic PII stripping using regex and simple heuristics.

Runs entirely in-process with zero network calls.  Target latency: <2 ms.
"""

from __future__ import annotations

import re

from inmobi_agent_ads.models import PiiReport, PiiStripResult

# ---------------------------------------------------------------------------
# Compiled regex patterns
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
)

_PHONE_RE = re.compile(
    r"(?<!\d)"
    r"(?:\+?\d{1,3}[\s\-]?)?"
    r"(?:\(?\d{2,4}\)?[\s\-]?)?"
    r"\d{3,4}[\s\-]?\d{3,4}"
    r"(?!\d)",
)

_URL_RE = re.compile(
    r"https?://[^\s,;\"'<>]+",
    re.IGNORECASE,
)

# Visa, MasterCard, Amex patterns (13-19 digits with optional separators)
_CREDIT_CARD_RE = re.compile(
    r"\b(?:\d[ \-]?){12,18}\d\b",
)

# Indian Aadhaar – 12 digits with optional spaces/dashes every 4
_AADHAAR_RE = re.compile(
    r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b",
)

# US SSN – XXX-XX-XXXX
_SSN_RE = re.compile(
    r"\b\d{3}-\d{2}-\d{4}\b",
)

# Simple salutation-based person name heuristic:
# Mr./Mrs./Ms./Dr./Prof. followed by one or two capitalised words
_NAME_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?",
)


def _count_and_replace(
    pattern: re.Pattern[str],
    text: str,
    replacement: str,
) -> tuple[str, int]:
    """Replace all matches and return (new_text, match_count)."""
    matches = pattern.findall(text)
    return pattern.sub(replacement, text), len(matches)


def strip_pii(text: str) -> PiiStripResult:
    """Remove PII from *text* and return the cleaned string plus a report."""
    report = PiiReport()

    text, report.emails = _count_and_replace(_EMAIL_RE, text, "[EMAIL]")
    text, report.urls = _count_and_replace(_URL_RE, text, "[URL]")
    text, report.credit_cards = _count_and_replace(_CREDIT_CARD_RE, text, "[CARD]")
    text, report.ssn_numbers = _count_and_replace(_SSN_RE, text, "[SSN]")
    text, report.aadhaar_numbers = _count_and_replace(_AADHAAR_RE, text, "[AADHAAR]")
    text, report.person_names = _count_and_replace(_NAME_RE, text, "[PERSON]")
    text, report.phone_numbers = _count_and_replace(_PHONE_RE, text, "[PHONE]")

    return PiiStripResult(stripped_text=text, report=report)
