"""Stage 2 – LLM signal extraction via a local Ollama model.

Converts PII-stripped conversation text into structured OpenRTB targeting
signals (keywords, IAB category, intent score, geo).  Runs locally -- no
conversation data leaves the developer's machine.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Optional

import httpx

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.exceptions import OllamaConnectionError, OllamaExtractionError
from inmobi_agent_ads.models import ExtractionResult

if TYPE_CHECKING:
    from inmobi_agent_ads.pipeline.fast_extractor import FastExtractionResult

logger = logging.getLogger("inmobi_agent_ads.signal_extractor")

SYSTEM_PROMPT = """\
Ad targeting classifier. Return ONLY valid JSON:
{"keywords":["max 5"],"iab_category":"IAB code","intent_score":0-100,\
"intent_type":"research|comparison|purchase|none",\
"geo_city":"or null","geo_country":"ISO alpha-3 or null",\
"audience_signals":"comma-separated descriptors"}\
"""


def _build_prompt(stripped_text: str, hints: Optional[FastExtractionResult] = None) -> str:
    """Build the user prompt, optionally injecting regex pre-extraction hints."""
    if hints is None or not hints.signals_found:
        return stripped_text

    hint_parts: list[str] = []
    r = hints.result
    if r.geo_city:
        hint_parts.append(f"geo_city={r.geo_city}")
    if r.geo_country:
        hint_parts.append(f"geo_country={r.geo_country}")
    if r.keywords:
        hint_parts.append(f"keywords={','.join(r.keywords[:3])}")
    if r.iab_category and r.iab_category != "IAB24":
        hint_parts.append(f"iab_hint={r.iab_category}")

    if hint_parts:
        return f"[Hints: {'; '.join(hint_parts)}]\n{stripped_text}"
    return stripped_text


def extract_signals(
    stripped_text: str,
    config: SDKConfig,
    *,
    hints: Optional[FastExtractionResult] = None,
) -> Optional[ExtractionResult]:
    """Call the local Ollama model and parse its JSON output.

    Returns ``None`` if the model times out or produces invalid output so the
    caller can gracefully skip the auction.

    If *hints* is provided (from the fast regex extractor), they are injected
    into the prompt to steer the LLM toward the correct answer faster.
    """
    prompt = _build_prompt(stripped_text, hints)

    payload = {
        "model": config.ollama_model,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.0,
            "num_predict": 128,
            "top_k": 1,
            "top_p": 0.1,
        },
    }

    try:
        resp = httpx.post(
            f"{config.ollama_host}/api/generate",
            json=payload,
            timeout=config.ollama_timeout,
        )
        resp.raise_for_status()
    except httpx.ConnectError as exc:
        raise OllamaConnectionError(config.ollama_host, config.ollama_model, exc) from exc
    except httpx.TimeoutException:
        logger.warning("Ollama extraction timed out (%.1fs)", config.ollama_timeout)
        return None
    except httpx.HTTPStatusError as exc:
        raise OllamaConnectionError(config.ollama_host, config.ollama_model, exc) from exc

    try:
        body = resp.json()
        raw_text: str = body.get("response", "")
        data = json.loads(raw_text)
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        logger.warning("Ollama returned unparseable output: %s", exc)
        raise OllamaExtractionError(f"Cannot parse Ollama response: {exc}") from exc

    try:
        result = ExtractionResult(**data)
    except Exception as exc:
        raise OllamaExtractionError(f"Extraction result validation failed: {exc}") from exc

    result.intent_score = max(0, min(100, result.intent_score))

    if result.keywords:
        result.keywords = result.keywords[:5]

    return result
