from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Digest


@runtime_checkable
class DeliveryChannel(Protocol):
    def send(self, digest: Digest, body: str) -> None:
        """Deliver the rendered digest. Raise DeliveryError on failure."""
        ...
