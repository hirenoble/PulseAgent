"""X (Twitter) collector (production). Uses the v2 recent-search API via httpx."""
from __future__ import annotations

from datetime import datetime, timezone

from ..exceptions import CollectorError
from ..logging_config import get_logger
from ..models import Post, Source

log = get_logger("collector.x")
_SEARCH_URL = "https://api.twitter.com/2/tweets/search/recent"


class XCollector:
    def __init__(self, bearer_token: str, query: str) -> None:
        try:
            import httpx  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise ImportError("`pip install httpx` to use the X collector.") from exc
        self._httpx = httpx
        self._token = bearer_token
        self._query = query

    def collect(self, limit: int = 100) -> list[Post]:
        params = {
            "query": f"{self._query} -is:retweet lang:en",
            "max_results": str(min(100, max(10, limit))),
            "tweet.fields": "created_at,public_metrics,author_id",
        }
        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            resp = self._httpx.get(_SEARCH_URL, params=params, headers=headers, timeout=20.0)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # noqa: BLE001
            raise CollectorError(f"X collection failed: {exc}") from exc
        posts: list[Post] = []
        for t in data.get("data", []):
            created = t.get("created_at")
            dt = datetime.fromisoformat(created.replace("Z", "+00:00")) if created \
                else datetime.now(timezone.utc)
            metrics = t.get("public_metrics", {})
            posts.append(Post.make(
                source=Source.X, author_handle=f"@{t.get('author_id', 'unknown')}",
                text=t.get("text", ""), created_at=dt,
                url=f"https://x.com/i/web/status/{t['id']}",
                score=int(metrics.get("like_count", 0)), id=f"x_{t['id']}",
            ))
        log.info("collected %d X posts", len(posts))
        return posts
