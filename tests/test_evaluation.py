import unittest

from pulseagent import constants as C
from pulseagent.evaluation.evaluator import Evaluator
from pulseagent.evaluation.metrics import (coverage, emerging_theme_recall,
                                            source_grounding, theme_coherence)
from pulseagent.models import RetrievedChunk, Sentiment, Severity, Theme
from _helpers import make_chunk


def _theme(tid, title, posts, kw, emerging=False):
    return Theme(id=tid, title=title, summary="", sentiment=Sentiment.NEGATIVE,
                 severity=Severity.HIGH, supporting_post_ids=posts, keywords=kw,
                 is_emerging=emerging, frequency=len(posts))


class TestEvaluation(unittest.TestCase):
    def test_coverage(self):
        themes = [_theme("a", "A", ["p1", "p2"], ["x"]), _theme("b", "B", ["p3"], ["y"])]
        self.assertEqual(coverage(themes, {"p1", "p2", "p3", "p4"}), 0.75)

    def test_grounding(self):
        themes = [_theme("a", "A", ["p1"], ["x"]), _theme("b", "B", [], ["y"])]
        self.assertEqual(source_grounding(themes), 0.5)

    def test_coherence_distinct_high(self):
        themes = [_theme("a", "A", ["p1"], ["crash"]), _theme("b", "B", ["p2"], ["battery"])]
        self.assertEqual(theme_coherence(themes), 1.0)

    def test_emerging_recall_stem_tolerant(self):
        themes = [_theme("a", "A", ["p1"], ["unauthorize", "charge"], emerging=True)]
        # seeded 'unauthorized' should match surfaced 'unauthorize'
        self.assertEqual(emerging_theme_recall(themes, ["unauthorized"]), 1.0)

    def test_report_targets_and_pass(self):
        ev = Evaluator(dict(C.DEFAULT_METRIC_TARGETS))
        themes = [_theme("a", "App crash", ["p1", "p2"], ["crash"])]
        evidence = [make_chunk("crash text", "p1"), make_chunk("more crash", "p2")]
        report = ev.evaluate(themes=themes, evidence=evidence,
                             retrieved=[RetrievedChunk(evidence[0], 0.9)],
                             latency_seconds=1.0, seeded_emerging_keywords=[],
                             digest_faithfulness=1.0)
        self.assertEqual(len(report.results), 8)
        names = {r.name for r in report.results}
        self.assertEqual(names, set(C.ALL_METRICS))

    def test_latency_lower_is_better(self):
        ev = Evaluator({**C.DEFAULT_METRIC_TARGETS, C.METRIC_LATENCY_S: 10.0})
        report = ev.evaluate(themes=[], evidence=[], retrieved=[], latency_seconds=5.0)
        latency = next(r for r in report.results if r.name == C.METRIC_LATENCY_S)
        self.assertTrue(latency.passed)


if __name__ == "__main__":
    unittest.main()
