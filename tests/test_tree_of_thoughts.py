import unittest

from _helpers import sample_chunks
from pulseagent.config import ToTConfig
from pulseagent.models import ThemeSet, ThoughtScore
from pulseagent.synthesis.synth_models import HeuristicSynthesisModel
from pulseagent.synthesis.tree_of_thoughts import TreeOfThoughts


class TestTreeOfThoughts(unittest.TestCase):
    def setUp(self):
        self.model = HeuristicSynthesisModel()
        self.chunks = sample_chunks()

    def test_produces_grounded_themes(self):
        tot = TreeOfThoughts(self.model, ToTConfig())
        result = tot.synthesize(self.chunks)
        self.assertGreater(len(result.theme_set.themes), 0)
        for t in result.theme_set.themes:
            self.assertTrue(t.is_grounded)
        self.assertGreaterEqual(result.confidence, 0.0)
        self.assertLessEqual(result.confidence, 1.0)

    def test_surfaces_emerging_signal(self):
        # 'unauthorized charge' and 'screenreader' appear once each; the reserved slot
        # should let at least one emerging theme survive.
        tot = TreeOfThoughts(self.model, ToTConfig())
        result = tot.synthesize(self.chunks)
        self.assertTrue(any(t.is_emerging for t in result.theme_set.themes))

    def test_empty_evidence_is_safe(self):
        tot = TreeOfThoughts(self.model, ToTConfig())
        result = tot.synthesize([])
        self.assertEqual(result.theme_set.themes, [])
        self.assertEqual(result.nodes_explored, 0)

    def test_reserved_slot_keeps_high_emerging_candidate(self):
        tot = TreeOfThoughts(self.model, ToTConfig(beam_width=3, reserved_emerging_slots=1))
        low_emerging = ThemeSet.of([])
        scored = [
            (ThemeSet.of([]), ThoughtScore(0.9, 0.9, 1.0, 0.0)),
            (ThemeSet.of([]), ThoughtScore(0.8, 0.8, 1.0, 0.0)),
            (ThemeSet.of([]), ThoughtScore(0.1, 0.1, 1.0, 0.95)),  # only high emerging
        ]
        # Give each a distinct id so selection can dedupe.
        for i, (ts, _) in enumerate(scored):
            ts.id = f"cand{i}"
        beam = tot._select_beam(scored)
        ids = {ts.id for ts, _ in beam}
        self.assertIn("cand2", ids)  # the high-emerging candidate is reserved in

    def test_determinism(self):
        tot = TreeOfThoughts(self.model, ToTConfig())
        a = tot.synthesize(self.chunks)
        b = tot.synthesize(self.chunks)
        self.assertEqual([t.title for t in a.theme_set.themes],
                         [t.title for t in b.theme_set.themes])


if __name__ == "__main__":
    unittest.main()
