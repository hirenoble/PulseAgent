"""Reddit collector (production). Uses PRAW; imported lazily."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence

from ..exceptions import CollectorError
from ..logging_config import get_logger
from ..models import Post, Source

log = get_logger("collector.reddit")


class RedditCollector:
    def __init__(self, client_id: str, client_secret: str, user_agent: str,
                 subreddits: Sequence[str]) -> None:
        try:
            import praw  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise ImportError("`pip install praw` to use the Reddit collector.") from exc
        self._reddit = praw.Reddit(client_id=client_id, client_secret=client_secret,
                                   user_agent=user_agent)
        self._subreddits = list(subreddits)

    def collect(self, limit: int = 200) -> list[Post]:
        posts: list[Post] = []
        try:
            per = max(1, limit // max(1, len(self._subreddits)))
            for sub in self._subreddits:
                for s in self._reddit.subreddit(sub).new(limit=per):
                    body = f"{s.title}\n\n{getattr(s, 'selftext', '')}".strip()
                    posts.append(Post.make(
                        source=Source.REDDIT,
                        author_handle=f"@{s.author.name}" if s.author else "@deleted",
                        text=body,
                        created_at=datetime.fromtimestamp(s.created_utc, tz=timezone.utc),
                        url=f"https://reddit.com{s.permalink}", score=int(s.score),
                        id=f"reddit_{s.id}", metadata={"subreddit": sub},
                    ))
        except Exception as exc:  # noqa: BLE001 - normalize to a typed domain error
            raise CollectorError(f"Reddit collection failed: {exc}") from exc
        log.info("collected %d Reddit posts", len(posts))
        return posts
