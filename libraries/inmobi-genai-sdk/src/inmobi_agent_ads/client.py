"""InMobiAdClient – the single public entry-point for the SDK.

Orchestrates the full ad pipeline:
  PII strip → Ollama extraction → Guardrails → OpenRTB build →
  SSP POST → Response parse → AdResult
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

import httpx

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.guardrails.engine import GuardrailEngine
from inmobi_agent_ads.models import AdResult
from inmobi_agent_ads.pipeline.openrtb_builder import build_bid_request
from inmobi_agent_ads.pipeline.openrtb_parser import parse_bid_response
from inmobi_agent_ads.pipeline.pii_stripper import strip_pii
from inmobi_agent_ads.pipeline.smart_extractor import smart_extract
from inmobi_agent_ads.pipeline.ssp_client import post_bid_request
from inmobi_agent_ads.utils.logger import setup_logger

logger = logging.getLogger("inmobi_agent_ads.client")


class InMobiAdClient:
    """Main SDK client – initialise once, call ``get_contextual_ad()`` per turn.

    Parameters match the spec in PROJECT_DESCRIPTION Section 5.1.
    """

    def __init__(
        self,
        agent_id: str,
        api_key: str,
        *,
        ollama_model: str = "llama3.2:3b",
        ollama_host: str = "http://localhost:11434",
        ollama_timeout: float = 5.0,
        ssp_endpoint: str = "http://localhost:8000/openrtb/bid",
        tmax: int = 150,
        intent_threshold: int = 70,
        frequency_cap: int = 2,
        blocked_categories: Optional[list[str]] = None,
        blocked_advertisers: Optional[list[str]] = None,
        bid_floor: float = 3.00,
        bid_expiry: int = 60,
        agent_name: str = "",
        agent_domain: str = "",
        agent_category: str = "",
        log_level: int = logging.INFO,
    ) -> None:
        self._config = SDKConfig(
            agent_id=agent_id,
            api_key=api_key,
            ollama_model=ollama_model,
            ollama_host=ollama_host,
            ollama_timeout=ollama_timeout,
            ssp_endpoint=ssp_endpoint,
            tmax=tmax,
            intent_threshold=intent_threshold,
            frequency_cap=frequency_cap,
            blocked_categories=blocked_categories or [],
            blocked_advertisers=blocked_advertisers or [],
            bid_floor=bid_floor,
            bid_expiry=bid_expiry,
            agent_name=agent_name,
            agent_domain=agent_domain,
            agent_category=agent_category,
        )

        self._guardrails = GuardrailEngine()
        self._turn_counters: dict[str, int] = {}
        self._lock = threading.Lock()

        setup_logger(log_level)
        logger.info(
            "InMobiAdClient initialised (agent=%s, model=%s, ssp=%s)",
            agent_id,
            ollama_model,
            ssp_endpoint,
        )

    @property
    def config(self) -> SDKConfig:
        return self._config

    def _get_turn(self, session_id: str) -> int:
        with self._lock:
            count = self._turn_counters.get(session_id, 0) + 1
            self._turn_counters[session_id] = count
            return count

    # ------------------------------------------------------------------
    # Primary API
    # ------------------------------------------------------------------

    def get_contextual_ad(
        self,
        context: str,
        session_id: str,
        user_consent_token: str,
    ) -> Optional[AdResult]:
        """Run the full ad pipeline and return an ``AdResult`` or ``None``.

        Returns ``None`` when:
        - Guardrails block (consent, frequency, intent, category)
        - Ollama extraction fails or times out
        - SSP returns no fill
        - Brand-safety re-check fails on the response
        """
        turn = self._get_turn(session_id)

        # Stage 1 – PII strip
        pii_result = strip_pii(context)
        logger.debug("PII stripped: %s", pii_result.report)

        # Stage 2 – Signal extraction (cache → regex → Ollama)
        try:
            extraction = smart_extract(pii_result.stripped_text, self._config)
        except Exception as exc:
            logger.warning("Signal extraction failed: %s", exc)
            return None

        if extraction is None:
            logger.info("Signal extraction returned None (all layers failed)")
            return None

        logger.debug(
            "Extraction: score=%d type=%s cat=%s keywords=%s",
            extraction.intent_score,
            extraction.intent_type,
            extraction.iab_category,
            extraction.keywords,
        )

        # Stage 2.5 – Guardrails
        guard = self._guardrails.run(
            context=context,
            extraction=extraction,
            config=self._config,
            session_id=session_id,
            user_consent_token=user_consent_token,
        )
        if not guard.passed:
            logger.info("Guardrail blocked: %s", guard.blocked_reason)
            return None

        # Stage 3a – Build OpenRTB bid request
        bid_request = build_bid_request(
            extraction=extraction,
            config=self._config,
            session_id=session_id,
            conversation_turn=turn,
        )

        # Stage 3b – POST to SSP
        try:
            bid_response = post_bid_request(bid_request, self._config)
        except Exception as exc:
            logger.warning("SSP request failed: %s", exc)
            return None

        # Stage 3c – Parse response
        ad_result = parse_bid_response(
            response=bid_response,
            config=self._config,
            request_id=bid_request.id,
        )

        if ad_result is None:
            logger.info("No fill from SSP")
            return None

        logger.info(
            "Ad received: '%s' (price=%.2f, seat=%s)",
            ad_result.headline,
            ad_result.win_price_usd,
            ad_result.auction_metadata.winning_seat,
        )

        return ad_result

    def fire_impression(self, ad_result: AdResult) -> None:
        """Fire impression and win-notice URLs for an ad that was displayed.

        Idempotent -- subsequent calls for the same AdResult are no-ops.
        Both URLs are fired in background daemon threads so the caller
        is never blocked.
        """

        def _fire_url(url: str, label: str) -> None:
            def _do() -> None:
                try:
                    httpx.get(url, timeout=5.0)
                    logger.debug("%s fired: %s", label, url)
                except Exception:
                    logger.warning("Failed to fire %s: %s", label, url)

            threading.Thread(target=_do, daemon=True).start()

        if ad_result.nurl and not ad_result._nurl_fired:
            ad_result._nurl_fired = True
            _fire_url(ad_result.nurl, "Win notice")

        if ad_result.impression_url and not ad_result._impression_fired:
            ad_result._impression_fired = True
            _fire_url(ad_result.impression_url, "Impression")

        self._guardrails.record_impression(self._config, "default")
