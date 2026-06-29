"""Guardrail 5: token-bucket rate limiter for outbound calls."""
from __future__ import annotations

import threading
import time

from ..exceptions import RateLimitExceeded


class RateLimiter:
    def __init__(self, max_per_minute: int) -> None:
        self._capacity = float(max_per_minute)
        self._tokens = float(max_per_minute)
        self._rate = max_per_minute / 60.0  # tokens per second
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        self._tokens = min(self._capacity, self._tokens + (now - self._last) * self._rate)
        self._last = now

    def try_acquire(self, tokens: float = 1.0) -> bool:
        with self._lock:
            self._refill()
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def acquire(self, tokens: float = 1.0, *, block: bool = False, timeout: float = 5.0) -> None:
        if self.try_acquire(tokens):
            return
        if not block:
            raise RateLimitExceeded("outbound rate budget exhausted")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            time.sleep(0.05)
            if self.try_acquire(tokens):
                return
        raise RateLimitExceeded("timed out waiting for rate budget")
