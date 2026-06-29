import unittest

from pulseagent.guardrails import (check_faithfulness, enforce_grounding, moderate,
                                    scrub_text, validate_posts)
from pulseagent.guardrails.rate_limit import RateLimiter
from pulseagent.exceptions import RateLimitExceeded
from pulseagent.models import Post, Sentiment, Severity, Source, Theme


class TestGuardrails(unittest.TestCase):
    def test_pii_redacts_email_and_phone_keeps_handle(self):
        text = "contact me at jane.doe@example.com or 415-555-1234, I'm @janedoe"
        out = scrub_text(text)
        self.assertNotIn("jane.doe@example.com", out)
        self.assertNotIn("415-555-1234", out)
        self.assertIn("@janedoe", out)

    def test_validation_drops_empty_and_dupes(self):
        a = Post.make(Source.FIXTURE, "@x", "a real piece of feedback", id="1")
        dupe = Post.make(Source.FIXTURE, "@x", "different text", id="1")
        empty = Post.make(Source.FIXTURE, "@y", "  ", id="2")
        valid, dropped = validate_posts([a, dupe, empty])
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, 2)

    def test_grounding_drops_unsupported_themes(self):
        grounded = Theme(id="g", title="t", summary="", sentiment=Sentiment.NEGATIVE,
                         severity=Severity.HIGH, supporting_post_ids=["p1"])
        ungrounded = Theme(id="u", title="t2", summary="", sentiment=Sentiment.NEUTRAL,
                           severity=Severity.LOW, supporting_post_ids=[])
        kept, dropped = enforce_grounding([grounded, ungrounded])
        self.assertEqual([t.id for t in kept], ["g"])
        self.assertEqual([t.id for t in dropped], ["u"])

    def test_moderation_redacts_blocklisted(self):
        clean, modified = moderate("you should kys honestly")
        self.assertTrue(modified)
        self.assertNotIn("kys", clean)

    def test_faithfulness_full_when_titles_present(self):
        themes = [Theme(id="a", title="Battery drain", summary="", sentiment=Sentiment.NEGATIVE,
                        severity=Severity.HIGH, supporting_post_ids=["p1"])]
        self.assertEqual(check_faithfulness("Report: Battery drain is bad", themes), 1.0)
        self.assertEqual(check_faithfulness("nothing relevant here", themes), 0.0)

    def test_rate_limiter_blocks_when_exhausted(self):
        rl = RateLimiter(max_per_minute=1)
        self.assertTrue(rl.try_acquire())
        with self.assertRaises(RateLimitExceeded):
            rl.acquire(block=False)


if __name__ == "__main__":
    unittest.main()
