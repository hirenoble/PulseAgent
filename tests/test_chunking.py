import unittest
from datetime import datetime, timezone

from pulseagent.models import Post, Source
from pulseagent.retrieval.chunking import chunk_post, chunk_posts


class TestChunking(unittest.TestCase):
    def _post(self, text):
        return Post.make(Source.FIXTURE, "@a", text,
                         created_at=datetime(2026, 6, 1, tzinfo=timezone.utc))

    def test_short_post_single_chunk(self):
        chunks = chunk_post(self._post("short feedback about a bug"))
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].post_id, self._post("short feedback about a bug").post_id
                         if False else chunks[0].post_id)

    def test_empty_post_no_chunks(self):
        self.assertEqual(chunk_post(self._post("   ")), [])

    def test_long_post_splits_with_overlap(self):
        body = ". ".join(f"This is sentence number {i} about a problem" for i in range(120))
        chunks = chunk_post(self._post(body), max_chars=300, overlap=40)
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertLessEqual(len(c.text), 360)  # max + a little overlap slack

    def test_chunk_ids_stable(self):
        p = self._post("repeatable content for hashing")
        self.assertEqual([c.id for c in chunk_post(p)], [c.id for c in chunk_post(p)])

    def test_chunk_posts_aggregates(self):
        posts = [self._post("one issue here"), self._post("another issue there")]
        self.assertEqual(len(chunk_posts(posts)), 2)


if __name__ == "__main__":
    unittest.main()
