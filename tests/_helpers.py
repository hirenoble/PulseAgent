from datetime import datetime, timezone

from pulseagent.models import Chunk, Post, Source, stable_id


def make_chunk(text: str, post_id: str, source: Source = Source.FIXTURE) -> Chunk:
    return Chunk(id=stable_id(post_id, text), post_id=post_id, text=text,
                source=source, created_at=datetime(2026, 6, 28, tzinfo=timezone.utc))


SAMPLE_TEXTS = [
    ("p1", "The app crashes every time I open the camera, total crash nightmare"),
    ("p2", "another crash on launch, app keeps crashing after the update"),
    ("p3", "crash crash crash, opening notifications crashes everything"),
    ("p4", "sync is so slow between my phone and laptop, slow sync is painful"),
    ("p5", "the sync delay is terrible, changes sync very slowly"),
    ("p6", "battery drain is insane, the app eats my battery in the background"),
    ("p7", "high battery usage and battery drain after the latest update"),
    ("p8", "I got an unauthorized charge on my card from this app, weird charge"),
    ("p9", "screenreader support is broken, accessibility is a mess now"),
]


def sample_chunks():
    return [make_chunk(t, pid) for pid, t in SAMPLE_TEXTS]
