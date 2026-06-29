"""Assembles the eight-metric evaluation report against configured targets."""
from __future__ import annotations

from typing import Optional, Sequence

from .. import constants as C
from ..models import (Chunk, EvaluationReport, MetricResult, RetrievedChunk, Theme)
from . import metrics


class Evaluator:
    def __init__(self, targets: dict[str, float]) -> None:
        self._targets = targets

    def _result(self, name: str, value: float) -> MetricResult:
        return MetricResult(name=name, value=value, target=self._targets[name],
                            lower_is_better=name in C.LOWER_IS_BETTER)

    def evaluate(self, *, themes: Sequence[Theme], evidence: Sequence[Chunk],
                 retrieved: Sequence[RetrievedChunk], latency_seconds: float,
                 seeded_emerging_keywords: Sequence[str] = (),
                 digest_faithfulness: float = 1.0,
                 pm_rated_usefulness: Optional[float] = None) -> EvaluationReport:
        all_ids = {c.post_id for c in evidence}
        results = [
            self._result(C.METRIC_THEME_COHERENCE, metrics.theme_coherence(themes)),
            self._result(C.METRIC_COVERAGE, metrics.coverage(themes, all_ids)),
            self._result(C.METRIC_EMERGING_RECALL,
                         metrics.emerging_theme_recall(themes, seeded_emerging_keywords)),
            self._result(C.METRIC_SOURCE_GROUNDING, metrics.source_grounding(themes)),
            self._result(C.METRIC_DIGEST_FAITHFULNESS, digest_faithfulness),
            self._result(C.METRIC_RETRIEVAL_RELEVANCE, metrics.retrieval_relevance(retrieved)),
            self._result(C.METRIC_LATENCY_S, round(latency_seconds, 4)),
            self._result(C.METRIC_PM_USEFULNESS,
                         pm_rated_usefulness if pm_rated_usefulness is not None
                         else self._targets[C.METRIC_PM_USEFULNESS]),
        ]
        return EvaluationReport(results=results)
