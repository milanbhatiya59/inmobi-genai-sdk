"""Guardrail engine – orchestrates all pre-auction checks.

Runs the checks in order:
  1. Manipulation detection (log only – does NOT block)
  2. Consent validation (blocks if invalid)
  3. Frequency cap (blocks if exceeded)
  4. Blocked category check (blocks if topic matches bcat)
  5. Intent threshold check (blocks if score too low)
"""

from __future__ import annotations

import logging

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.guardrails.consent import validate_consent
from inmobi_agent_ads.guardrails.frequency import FrequencyManager
from inmobi_agent_ads.guardrails.manipulation import check_manipulation
from inmobi_agent_ads.models import ExtractionResult, GuardrailResult
from inmobi_agent_ads.utils.iab_categories import blocked_names_to_bcat

logger = logging.getLogger("inmobi_agent_ads.guardrails")


class GuardrailEngine:
    """Stateful guardrail engine holding frequency state across calls."""

    def __init__(self) -> None:
        self.frequency_manager = FrequencyManager()

    def run(
        self,
        context: str,
        extraction: ExtractionResult,
        config: SDKConfig,
        session_id: str,
        user_consent_token: str,
    ) -> GuardrailResult:
        """Run all pre-auction guardrail checks.

        Returns a ``GuardrailResult`` indicating pass/fail and reason.
        """
        # 1. Manipulation detection – log only
        manip = check_manipulation(context)
        if manip.detected:
            logger.info(
                "Manipulation detected (patterns: %s) – continuing pipeline",
                ", ".join(manip.patterns_matched),
            )

        # 2. Consent validation
        consent = validate_consent(user_consent_token)
        if not consent.valid:
            return GuardrailResult(
                passed=False,
                blocked_reason=f"Consent invalid: {consent.reason}",
            )

        # 3. Frequency cap
        if not self.frequency_manager.check(config.agent_id, session_id, config.frequency_cap):
            return GuardrailResult(
                passed=False,
                blocked_reason=(
                    f"Frequency cap reached ({config.frequency_cap} per session)"
                ),
            )

        # 4. Blocked category check
        bcat = blocked_names_to_bcat(config.blocked_categories)
        if extraction.iab_category in bcat:
            return GuardrailResult(
                passed=False,
                blocked_reason=f"Topic category {extraction.iab_category} is blocked",
            )

        # 5. Intent threshold
        if extraction.intent_score < config.intent_threshold:
            return GuardrailResult(
                passed=False,
                blocked_reason=(
                    f"Intent score {extraction.intent_score} below "
                    f"threshold {config.intent_threshold}"
                ),
            )

        return GuardrailResult(passed=True)

    def record_impression(self, config: SDKConfig, session_id: str) -> None:
        """Increment the frequency counter after an impression fires."""
        self.frequency_manager.increment(config.agent_id, session_id)
