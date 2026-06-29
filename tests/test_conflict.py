import unittest

from pulseagent.conflict import ConflictResolver
from pulseagent.models import Sentiment, Severity, Theme


def _theme(title, sentiment, severity):
    return Theme(id=title, title=title, summary="s", sentiment=sentiment,
                 severity=severity, supporting_post_ids=["p1"], frequency=1)


class TestConflict(unittest.TestCase):
    def test_sentiment_flip_triggers_resolving(self):
        new = [_theme("Battery life", Sentiment.POSITIVE, Severity.LOW)]
        prior = [_theme("Battery life", Sentiment.NEGATIVE, Severity.HIGH)]
        res = ConflictResolver().reconcile(new, prior)
        self.assertTrue(res.resolving)
        self.assertTrue(res.themes[0].summary.startswith("[resolving]"))
        self.assertEqual(res.themes[0].severity, Severity.HIGH)  # keeps more severe

    def test_no_conflict_when_consistent(self):
        new = [_theme("Crash on launch", Sentiment.NEGATIVE, Severity.CRITICAL)]
        prior = [_theme("Crash on launch", Sentiment.NEGATIVE, Severity.CRITICAL)]
        res = ConflictResolver().reconcile(new, prior)
        self.assertFalse(res.resolving)

    def test_unrelated_titles_do_not_conflict(self):
        new = [_theme("Login issues", Sentiment.POSITIVE, Severity.LOW)]
        prior = [_theme("Battery drain", Sentiment.NEGATIVE, Severity.HIGH)]
        self.assertFalse(ConflictResolver().reconcile(new, prior).resolving)


if __name__ == "__main__":
    unittest.main()
