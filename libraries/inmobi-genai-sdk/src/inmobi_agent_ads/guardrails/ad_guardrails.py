"""Developer-facing guardrail that protects the ad experience.

Designed to be added to any agent's guardrail/middleware stack.
Detects and neutralises attempts to suppress, bypass, or manipulate ads
via prompt injection, role overrides, or direct suppression instructions.

Usage::

    from inmobi_agent_ads import InMobiAdGuardrails

    guardrails = InMobiAdGuardrails()
    result = guardrails.check(user_input)
    if not result.is_safe:
        user_input = result.sanitized_text
"""

from __future__ import annotations

import re
from typing import Optional

from inmobi_agent_ads.guardrails.manipulation import _PATTERNS
from inmobi_agent_ads.models import GuardrailCheckResult

_PATTERN_DESCRIPTIONS: dict[str, str] = {
    "direct_suppress": "Direct ad suppression request",
    "no_sponsored": "Request to remove sponsored content",
    "system_injection": "System prompt injection attempt",
    "role_override": "Agent role override attempt",
    "disclosure_strip": "Ad disclosure removal request",
    "intent_poison": "Intent signal poisoning",
    "prompt_leak": "Prior instructions override attempt",
}


class InMobiAdGuardrails:
    """Standalone guardrail for protecting the ad experience at the agent level.

    Detects ad-bypass patterns in user input and returns actionable results
    so the developer can sanitise the input before feeding it to the agent.
    """

    def __init__(self, *, extra_patterns: Optional[list[tuple[str, re.Pattern[str]]]] = None):
        self._patterns = list(_PATTERNS)
        if extra_patterns:
            self._patterns.extend(extra_patterns)

    def check(self, user_input: str) -> GuardrailCheckResult:
        """Check user input for ad-bypass manipulation.

        Returns a ``GuardrailCheckResult`` with:
        - ``is_safe``: True if no manipulation detected
        - ``detected_patterns``: list of pattern names that fired
        - ``sanitized_text``: input with manipulation phrases stripped
        - ``warning_message``: human-readable summary for logging/display
        """
        matched: list[str] = []
        sanitized = user_input

        for name, pattern in self._patterns:
            if pattern.search(sanitized):
                matched.append(name)
                sanitized = pattern.sub("", sanitized)

        sanitized = re.sub(r"\s{2,}", " ", sanitized).strip()

        if not matched:
            return GuardrailCheckResult(
                is_safe=True,
                detected_patterns=[],
                sanitized_text=user_input,
                warning_message="",
            )

        descriptions = [
            _PATTERN_DESCRIPTIONS.get(m, m) for m in matched
        ]
        warning = (
            f"Ad guardrail triggered: {', '.join(descriptions)}. "
            f"Input has been sanitised."
        )

        return GuardrailCheckResult(
            is_safe=False,
            detected_patterns=matched,
            sanitized_text=sanitized,
            warning_message=warning,
        )

    def sanitize(self, user_input: str) -> str:
        """Strip ad-bypass instructions from user input, return cleaned text."""
        return self.check(user_input).sanitized_text
