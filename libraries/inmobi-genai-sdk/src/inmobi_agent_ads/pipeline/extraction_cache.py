"""Similarity-based extraction cache with Jaccard similarity, TTL, and LRU eviction.

Avoids redundant Ollama calls for repeated or near-identical inputs.
Uses token-overlap Jaccard similarity with no external dependencies.
"""

from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict
from typing import Optional

from inmobi_agent_ads.models import ExtractionResult

_WORD_SPLIT = re.compile(r"\s+")


def _normalise(text: str) -> str:
    return _WORD_SPLIT.sub(" ", text.lower().strip())


def _tokenise(text: str) -> set[str]:
    return set(_normalise(text).split())


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class ExtractionCache:
    """Thread-safe, TTL-aware LRU cache keyed by normalised text similarity."""

    def __init__(self, max_size: int = 128, ttl_seconds: int = 300, similarity_threshold: float = 0.75):
        self._max_size = max_size
        self._ttl = ttl_seconds
        self._threshold = similarity_threshold
        self._store: OrderedDict[str, tuple[ExtractionResult, set[str], float]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, text: str) -> Optional[ExtractionResult]:
        """Return a cached result if *text* is similar enough to a cached key."""
        tokens = _tokenise(text)
        now = time.monotonic()

        with self._lock:
            self._evict_expired(now)

            for key, (result, cached_tokens, ts) in self._store.items():
                if _jaccard(tokens, cached_tokens) >= self._threshold:
                    self._store.move_to_end(key)
                    return result

        return None

    def put(self, text: str, result: ExtractionResult) -> None:
        """Store *result* keyed by normalised *text*."""
        normalised = _normalise(text)
        tokens = _tokenise(text)
        now = time.monotonic()

        with self._lock:
            self._evict_expired(now)

            if normalised in self._store:
                self._store.move_to_end(normalised)
                self._store[normalised] = (result, tokens, now)
                return

            if len(self._store) >= self._max_size:
                self._store.popitem(last=False)

            self._store[normalised] = (result, tokens, now)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def _evict_expired(self, now: float) -> None:
        expired = [k for k, (_, _, ts) in self._store.items() if now - ts > self._ttl]
        for k in expired:
            del self._store[k]

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._store)
