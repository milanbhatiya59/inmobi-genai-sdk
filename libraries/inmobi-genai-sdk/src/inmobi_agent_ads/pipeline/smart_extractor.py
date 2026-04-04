"""Multi-layer signal extraction orchestrator.

Chains three extraction layers for optimal latency:
  1. Similarity cache  (~0ms on hit)
  2. Fast regex/keyword extractor  (<1ms)
  3. Ollama LLM extractor  (~1-3s, with optimized prompt + regex hints)

The cache stores results from both regex and LLM paths so identical or
near-identical inputs are answered instantly on subsequent calls.
"""

from __future__ import annotations

import logging
from typing import Optional

from inmobi_agent_ads.config import SDKConfig
from inmobi_agent_ads.models import ExtractionResult
from inmobi_agent_ads.pipeline.extraction_cache import ExtractionCache
from inmobi_agent_ads.pipeline.fast_extractor import fast_extract
from inmobi_agent_ads.pipeline.signal_extractor import extract_signals

logger = logging.getLogger("inmobi_agent_ads.smart_extractor")

_DEFAULT_CONFIDENCE_THRESHOLD = 0.7

_global_cache: Optional[ExtractionCache] = None


def _get_cache(config: SDKConfig) -> ExtractionCache:
    """Lazily initialise or return the global extraction cache."""
    global _global_cache
    if _global_cache is None:
        _global_cache = ExtractionCache(
            max_size=config.extraction_cache_size,
            ttl_seconds=config.extraction_cache_ttl,
        )
    return _global_cache


def reset_cache() -> None:
    """Clear the global cache (useful for testing)."""
    global _global_cache
    if _global_cache is not None:
        _global_cache.clear()
        _global_cache = None


def smart_extract(
    text: str,
    config: SDKConfig,
    *,
    confidence_threshold: float = _DEFAULT_CONFIDENCE_THRESHOLD,
) -> Optional[ExtractionResult]:
    """Multi-layer extraction: cache -> regex -> LLM.

    Returns an ``ExtractionResult`` or ``None`` if all layers fail.
    """
    cache = _get_cache(config)

    # Layer 1: Similarity cache
    cached = cache.get(text)
    if cached is not None:
        logger.debug("Cache HIT (cache_size=%d)", cache.size)
        return cached

    # Layer 2: Fast regex/keyword extraction
    fast_result = fast_extract(text)
    logger.debug(
        "Fast extractor: confidence=%.2f, signals=%s",
        fast_result.confidence,
        fast_result.signals_found,
    )

    if fast_result.confidence >= confidence_threshold:
        logger.info(
            "Fast extractor sufficient (confidence=%.2f >= %.2f), skipping Ollama",
            fast_result.confidence,
            confidence_threshold,
        )
        cache.put(text, fast_result.result)
        return fast_result.result

    # Layer 3: Ollama LLM with regex hints
    try:
        result = extract_signals(text, config, hints=fast_result)
    except Exception as exc:
        logger.warning("LLM extraction failed: %s — falling back to regex result", exc)
        if fast_result.confidence > 0.0:
            cache.put(text, fast_result.result)
            return fast_result.result
        return None

    if result is None:
        logger.info("LLM returned None — using regex fallback (confidence=%.2f)", fast_result.confidence)
        if fast_result.confidence > 0.0:
            cache.put(text, fast_result.result)
            return fast_result.result
        return None

    cache.put(text, result)
    return result
