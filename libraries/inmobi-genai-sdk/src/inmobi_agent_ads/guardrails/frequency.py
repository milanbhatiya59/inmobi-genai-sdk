"""In-memory frequency manager.

Tracks ad impressions per session fingerprint with a 1-hour TTL.
Thread-safe via threading.Lock.
"""

from __future__ import annotations

import hashlib
import threading
import time


class FrequencyManager:
    """Track impression counts per session to enforce frequency caps."""

    def __init__(self, ttl_seconds: float = 3600.0):
        self._ttl = ttl_seconds
        self._store: dict[str, tuple[int, float]] = {}  # fingerprint → (count, last_seen)
        self._lock = threading.Lock()

    @staticmethod
    def _fingerprint(agent_id: str, session_id: str) -> str:
        raw = f"{agent_id}:{session_id}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def _prune(self) -> None:
        """Remove entries older than TTL.  Must be called under lock."""
        now = time.monotonic()
        expired = [k for k, (_, ts) in self._store.items() if now - ts > self._ttl]
        for k in expired:
            del self._store[k]

    def check(self, agent_id: str, session_id: str, cap: int) -> bool:
        """Return True if the session is under the frequency cap."""
        fp = self._fingerprint(agent_id, session_id)
        with self._lock:
            self._prune()
            count, _ = self._store.get(fp, (0, 0.0))
            return count < cap

    def increment(self, agent_id: str, session_id: str) -> int:
        """Record one impression and return the new count."""
        fp = self._fingerprint(agent_id, session_id)
        with self._lock:
            count, _ = self._store.get(fp, (0, 0.0))
            count += 1
            self._store[fp] = (count, time.monotonic())
            return count

    def get_count(self, agent_id: str, session_id: str) -> int:
        fp = self._fingerprint(agent_id, session_id)
        with self._lock:
            count, _ = self._store.get(fp, (0, 0.0))
            return count
