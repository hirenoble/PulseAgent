"""Domain models.

Plain ``dataclasses`` (stdlib) keep the core dependency-free and fully runnable in the
offline demo profile. Each model carries only data plus light derived helpers; behavior
lives in the services that operate on them.
"""
from __future__ import annotations

import enum
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


class Source(str, enum.Enum):
    REDDIT = "reddit"
    X = "x"
    FIXTURE = "fixture"


class Sentiment(str, enum.Enum):
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    POSITIVE = "positive"
    MIXED = "mixed"


class Severity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PipelineStatus(str, enum.Enum):
    OK = "ok"
    RESOLVING = "resolving"          # short- vs long-term signals being reconciled
    NEEDS_HUMAN = "needs_human"      # an intervention trigger fired
    DEGRADED = "degraded"            # a soft guardrail/fallback engaged


class InterventionTrigger(str, enum.Enum):
    LOW_CONFIDENCE = "low_synthesis_confidence"
    CONFLICTING_SIGNALS = "unresolved_conflicting_signals"
    SENSITIVE_CONTENT = "sensitive_content_detected"
    SOURCE_FAILURE = "source_api_failure_or_anomaly"
    VOLUME_ANOMALY = "abnormal_volume_spike"
    PM_OVERRIDE = "pm_requested_review"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def stable_id(*parts: str) -> str:
    """Deterministic short id from arbitrary parts (reproducible across runs)."""
    digest = hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()
    return digest[:16]


@dataclass(slots=True)
class Post:
    """A single public post collected from a source."""
    id: str
    source: Source
    author_handle: str
    text: str
    created_at: datetime
    url: str = ""
    score: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def make(cls, source: Source, author_handle: str, text: str,
             created_at: Optional[datetime] = None, **kw: Any) -> "Post":
        created = created_at or _utcnow()
        pid = kw.pop("id", None) or stable_id(source.value, author_handle, text, created.isoformat())
        return cls(id=pid, source=source, author_handle=author_handle, text=text,
                   created_at=created, **kw)


@dataclass(slots=True)
class Chunk:
    """A retrievable unit of text derived from a post."""
    id: str
    post_id: str
    text: str
    source: Source
    created_at: datetime
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RetrievedChunk:
    chunk: Chunk
    score: float  # similarity in [0, 1]


@dataclass(slots=True)
class Theme:
    """A synthesized recurring or emerging theme."""
    id: str
    title: str
    summary: str
    sentiment: Sentiment
    severity: Severity
    supporting_post_ids: list[str] = field(default_factory=list)
    frequency: int = 0
    is_emerging: bool = False
    confidence: float = 0.0
    keywords: list[str] = field(default_factory=list)

    @property
    def is_grounded(self) -> bool:
        return len(self.supporting_post_ids) > 0


@dataclass(slots=True)
class ThemeSet:
    """A candidate clustering of evidence into themes (a Tree-of-Thoughts "thought")."""
    id: str
    themes: list[Theme] = field(default_factory=list)

    @classmethod
    def of(cls, themes: list[Theme]) -> "ThemeSet":
        return cls(id=stable_id(*[t.title for t in themes]) or "empty", themes=list(themes))


@dataclass(slots=True)
class ThoughtScore:
    """Multi-objective score for a candidate ThemeSet."""
    coherence: float
    coverage: float
    grounding: float
    emerging_coverage: float

    @property
    def overall(self) -> float:
        # Weighted scalarization. Coverage and grounding dominate (a digest that misses
        # issues or makes ungrounded claims is the worst outcome), and emerging coverage
        # is weighted enough that surfacing small signals is preferred over collapsing
        # everything into a few tidy buckets.
        return (0.15 * self.coherence + 0.35 * self.coverage
                + 0.25 * self.grounding + 0.25 * self.emerging_coverage)


@dataclass(slots=True)
class InterventionFlag:
    trigger: InterventionTrigger
    detail: str
    severity: Severity = Severity.MEDIUM


@dataclass(slots=True)
class Digest:
    """The deliverable sent to a PM."""
    id: str
    generated_at: datetime
    window_label: str
    themes: list[Theme]
    summary_text: str = ""
    status: PipelineStatus = PipelineStatus.OK
    flags: list[InterventionFlag] = field(default_factory=list)

    @classmethod
    def make(cls, window_label: str, themes: list[Theme], **kw: Any) -> "Digest":
        now = _utcnow()
        return cls(id=stable_id("digest", window_label, now.isoformat()),
                   generated_at=now, window_label=window_label, themes=themes, **kw)


@dataclass(slots=True)
class MetricResult:
    name: str
    value: float
    target: float
    lower_is_better: bool = False

    @property
    def passed(self) -> bool:
        return self.value <= self.target if self.lower_is_better else self.value >= self.target


@dataclass(slots=True)
class EvaluationReport:
    results: list[MetricResult]

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    def as_dict(self) -> dict[str, Any]:
        return {
            "all_passed": self.all_passed,
            "metrics": {
                r.name: {"value": round(r.value, 4), "target": r.target, "passed": r.passed}
                for r in self.results
            },
        }
