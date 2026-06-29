"""WhatsApp delivery via the Meta Cloud API (production). httpx imported lazily."""
from __future__ import annotations

from ..exceptions import DeliveryError
from ..guardrails.rate_limit import RateLimiter
from ..logging_config import get_logger
from ..models import Digest

log = get_logger("delivery.whatsapp")


class WhatsAppDelivery:
    def __init__(self, token: str, phone_id: str, to: str,
                 rate_limiter: RateLimiter | None = None) -> None:
        try:
            import httpx  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise ImportError("`pip install httpx` to use WhatsApp delivery.") from exc
        self._httpx = httpx
        self._url = f"https://graph.facebook.com/v20.0/{phone_id}/messages"
        self._token = token
        self._to = to
        self._rl = rate_limiter

    def send(self, digest: Digest, body: str) -> None:
        if self._rl is not None:
            self._rl.acquire(block=True)
        payload = {"messaging_product": "whatsapp", "to": self._to, "type": "text",
                   "text": {"body": body[:4096]}}
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            resp = self._httpx.post(self._url, json=payload, headers=headers, timeout=20.0)
            resp.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            raise DeliveryError(f"WhatsApp delivery failed: {exc}") from exc
        log.info("digest %s delivered to WhatsApp recipient", digest.id)
