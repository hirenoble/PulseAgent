"""Tree-of-Thoughts synthesis via beam search.

The search explores the space of candidate *theme sets*. Each node is a candidate; each
edge is a refine/merge/split/emerge operation produced by a :class:`SynthesisModel`.

Beam selection is the distinctive part: of ``beam_width`` slots, ``reserved_emerging_slots``
are filled by the candidates with the highest *emerging coverage* rather than the highest
overall score. This guarantees that small but important signals are not pruned away by
high-volume topics - a direct response to the product's need to catch issues early.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..config import ToTConfig
from ..logging_config import get_logger
from ..models import Chunk, ThemeSet, ThoughtScore
from .synth_models import SynthesisModel

log = get_logger("synthesis.tot")


@dataclass(slots=True)
class ToTResult:
    theme_set: ThemeSet
    score: ThoughtScore
    nodes_explored: int

    @property
    def confidence(self) -> float:
        return self.score.overall


class TreeOfThoughts:
    def __init__(self, model: SynthesisModel, config: ToTConfig) -> None:
        config.validate()
        self._model = model
        self._cfg = config

    def _select_beam(self, scored: list[tuple[ThemeSet, ThoughtScore]]
                     ) -> list[tuple[ThemeSet, ThoughtScore]]:
        cfg = self._cfg
        by_overall = sorted(scored, key=lambda x: x[1].overall, reverse=True)
        primary_slots = cfg.beam_width - cfg.reserved_emerging_slots
        beam = by_overall[:primary_slots]
        chosen_ids = {ts.id for ts, _ in beam}
        # Fill reserved slots with the best *emerging-coverage* candidates not already in.
        by_emerging = sorted(scored, key=lambda x: x[1].emerging_coverage, reverse=True)
        for ts, sc in by_emerging:
            if len(beam) >= cfg.beam_width:
                break
            if ts.id not in chosen_ids:
                beam.append((ts, sc))
                chosen_ids.add(ts.id)
        return beam

    def synthesize(self, evidence: Sequence[Chunk]) -> ToTResult:
        if not evidence:
            empty = ThemeSet.of([])
            return ToTResult(empty, self._model.evaluate(evidence, empty), 0)

        root = ThemeSet.of([])
        initial = self._model.propose(evidence, root, self._cfg.branching_factor)
        scored = [(ts, self._model.evaluate(evidence, ts)) for ts in initial]
        nodes = len(scored)
        beam = self._select_beam(scored)
        best = max(scored, key=lambda x: x[1].overall)

        for depth in range(self._cfg.depth):
            candidates: dict[str, ThemeSet] = {}
            for ts, _ in beam:
                for child in self._model.propose(evidence, ts, self._cfg.branching_factor):
                    candidates[child.id] = child
            scored = [(ts, self._model.evaluate(evidence, ts)) for ts in candidates.values()]
            nodes += len(scored)
            if not scored:
                break
            beam = self._select_beam(scored)
            round_best = max(scored, key=lambda x: x[1].overall)
            if round_best[1].overall > best[1].overall:
                best = round_best
            log.info("ToT depth %d: %d candidates, best overall=%.3f",
                     depth + 1, len(scored), best[1].overall)

        return ToTResult(theme_set=best[0], score=best[1], nodes_explored=nodes)
