from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Post


@runtime_checkable
class Collector(Protocol):
    def collect(self, limit: int = 200) -> list[Post]:
        """Fetch recent public posts. Implementations must raise CollectorError on
        unrecoverable failure so the orchestrator can engage the API-failure fallback."""
        ...
