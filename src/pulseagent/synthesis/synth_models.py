"""Synthesis models that power the Tree-of-Thoughts search.

A :class:`SynthesisModel` knows how to (a) *propose* alternative candidate theme sets
given evidence and a parent candidate, and (b) *evaluate* a candidate on four axes. The
ToT engine is agnostic to which implementation it uses:

* :class:`HeuristicSynthesisModel` - deterministic, dependency-free; powers the demo.
* :class:`LLMSynthesisModel` - prompts an :class:`~pulseagent.llm.base.LLMClient`.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Protocol, Sequence, runtime_checkable

from ..constants import EMERGING_MAX_FREQUENCY
from ..llm.base import LLMClient
from ..models import (Chunk, Sentiment, Severity, Theme, ThemeSet, ThoughtScore, stable_id)
from . import prompts

_TOKEN_RE = re.compile(r"[a-z][a-z']{2,}")
_STOPWORDS = frozenset("""
the a an and or but to of in on for with is are was were be been being it this that these
those i you we they he she my your our their app it's im ive dont cant just really very so
too can will would could should have has had do does did not no yes get got make made
never anyone else also lately since every getting really actually basically maybe please
pls thing things someone something anything nothing today yesterday whole about there here
when what why how who from your you're they're how's still even much many more most some any
""".split())
_NEG = frozenset("crash crashes crashing bug bugs broken slow lag laggy freeze freezes error "
                 "errors fail fails failing terrible awful hate worst annoying useless cant "
                 "wont broken expensive overpriced confusing missing".split())
_POS = frozenset("love great awesome amazing excellent perfect smooth fast helpful intuitive "
                 "best fantastic wonderful reliable".split())
_CRITICAL = frozenset("security breach leak password crash data loss charged refund "
                      "unauthorize unauthorized charge".split())
_REQUEST = frozenset("wish want need add support feature request please hoping would".split())


def _stem(tok: str) -> str:
    """A deliberately light stemmer: conflates common inflections (crash/crashes/
    crashing, charge/charged) so keyword clustering is not fragmented by surface form.
    Not linguistically complete - just enough to group feedback reliably."""
    if len(tok) > 5 and tok.endswith("ing"):
        return tok[:-3]
    if len(tok) > 4 and tok.endswith("ed"):
        return tok[:-1]
    if len(tok) > 4 and tok.endswith("es"):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def _tokens(text: str) -> list[str]:
    raw = (t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS)
    return [s for s in (_stem(t) for t in raw) if s not in _STOPWORDS]


def _sentiment(text: str) -> Sentiment:
    toks = set(_tokens(text))
    neg, pos = len(toks & _NEG), len(toks & _POS)
    if neg and pos:
        return Sentiment.MIXED
    if neg:
        return Sentiment.NEGATIVE
    if pos:
        return Sentiment.POSITIVE
    return Sentiment.NEUTRAL


def _severity(text: str, sentiment: Sentiment, frequency: int) -> Severity:
    toks = set(_tokens(text))
    if toks & _CRITICAL:
        return Severity.CRITICAL
    if sentiment in (Sentiment.NEGATIVE, Sentiment.MIXED):
        return Severity.HIGH if frequency >= 3 else Severity.MEDIUM
    return Severity.LOW


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@runtime_checkable
class SynthesisModel(Protocol):
    def propose(self, evidence: Sequence[Chunk], parent: ThemeSet, n_children: int) -> list[ThemeSet]:
        ...

    def evaluate(self, evidence: Sequence[Chunk], candidate: ThemeSet) -> ThoughtScore:
        ...


class HeuristicSynthesisModel:
    """Deterministic keyword-clustering synthesizer used offline."""

    def _theme_from_cluster(self, keyword: str, chunks: list[Chunk]) -> Theme:
        post_ids = sorted({c.post_id for c in chunks})
        text_blob = " ".join(c.text for c in chunks)
        freq = len(post_ids)
        sentiment = _sentiment(text_blob)
        severity = _severity(text_blob, sentiment, freq)
        kw_counts = Counter(t for c in chunks for t in _tokens(c.text))
        keywords = [w for w, _ in kw_counts.most_common(6)]
        primary = keywords[0] if keywords else keyword
        if sentiment in (Sentiment.NEGATIVE, Sentiment.MIXED):
            title = f"Complaints about \u2018{primary}\u2019"
        elif sentiment is Sentiment.POSITIVE:
            title = f"Praise for \u2018{primary}\u2019"
        else:
            title = f"Mentions of \u2018{primary}\u2019"
        rep = min(chunks, key=lambda c: len(c.text))  # shortest = most on-point
        summary = (f"{freq} post(s); top terms: {', '.join(keywords[:4])}. "
                   f"Representative: \u201c{rep.text[:140].strip()}\u201d")
        return Theme(
            id=stable_id("theme", primary, *post_ids),
            title=title, summary=summary, sentiment=sentiment, severity=severity,
            supporting_post_ids=post_ids, frequency=freq,
            is_emerging=freq <= EMERGING_MAX_FREQUENCY, confidence=min(1.0, 0.4 + 0.1 * freq),
            keywords=keywords,
        )

    def _cluster(self, evidence: Sequence[Chunk], n_topics: int) -> ThemeSet:
        # Map each candidate topic keyword to the set of posts that mention it.
        post_kw: dict[str, set[str]] = {}
        for c in evidence:
            for t in set(_tokens(c.text)):
                post_kw.setdefault(t, set()).add(c.post_id)
        num_posts = len({c.post_id for c in evidence}) or 1
        # Drop "generic" tokens that appear in too large a share of posts (e.g. the
        # product name): they make poor, non-discriminating theme seeds.
        max_df = max(2, int(0.35 * num_posts))
        seeds = {kw: ps for kw, ps in post_kw.items() if 1 <= len(ps) <= max_df}
        if not seeds:
            seeds = post_kw
        ranked = sorted(seeds.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        topics = [kw for kw, _ in ranked[:max(1, n_topics)]]
        topic_df = {t: len(seeds.get(t, post_kw.get(t, set()))) for t in topics}
        clusters: dict[str, list[Chunk]] = {t: [] for t in topics}
        for c in evidence:
            toks = set(_tokens(c.text))
            present = [t for t in topics if t in toks]
            if present:  # assign to the most "central" (most frequent) matching topic
                clusters[max(present, key=lambda t: topic_df[t])].append(c)
        themes = [self._theme_from_cluster(kw, cs) for kw, cs in clusters.items() if cs]
        return ThemeSet.of(themes)

    def propose(self, evidence: Sequence[Chunk], parent: ThemeSet, n_children: int) -> list[ThemeSet]:
        if not evidence:
            return [ThemeSet.of([])]
        if not parent.themes:
            # Depth 0: initial clusterings at varying granularity.
            base = max(2, min(8, len(evidence) // 2))
            grans = [base, base + 1, max(1, base - 1), base + 2]
            return [self._cluster(evidence, g) for g in grans[:n_children]]
        children: list[ThemeSet] = [parent]  # allow "stay" so search never regresses
        # Refinement op 1: merge the two most keyword-similar themes.
        if len(parent.themes) >= 2:
            merged = self._merge_closest(parent)
            children.append(merged)
        # Refinement op 2: split the largest theme by re-clustering its evidence.
        children.append(self._split_largest(parent, evidence))
        # Refinement op 3: surface an emerging theme from rare keywords.
        children.append(self._add_emerging(parent, evidence))
        return children[:n_children]

    def _merge_closest(self, ts: ThemeSet) -> ThemeSet:
        best = (None, -1.0)
        for i in range(len(ts.themes)):
            for j in range(i + 1, len(ts.themes)):
                sim = _jaccard(set(ts.themes[i].keywords), set(ts.themes[j].keywords))
                if sim > best[1]:
                    best = ((i, j), sim)
        if best[0] is None or best[1] < 0.34:
            return ts  # nothing genuinely similar enough to merge
        i, j = best[0]
        a, b = ts.themes[i], ts.themes[j]
        _lq, _rq = "\u2018", "\u2019"
        b_label = b.title.split(_lq)[-1].rstrip(_rq)
        merged = Theme(
            id=stable_id("merge", a.id, b.id),
            title=f"{a.title} / {b_label}",
            summary=f"{a.summary} | {b.summary}",
            sentiment=a.sentiment if a.frequency >= b.frequency else b.sentiment,
            severity=max(a.severity, b.severity, key=lambda s: list(Severity).index(s)),
            supporting_post_ids=sorted(set(a.supporting_post_ids) | set(b.supporting_post_ids)),
            frequency=len(set(a.supporting_post_ids) | set(b.supporting_post_ids)),
            is_emerging=False, confidence=(a.confidence + b.confidence) / 2,
            keywords=list(dict.fromkeys(a.keywords + b.keywords))[:6],
        )
        rest = [t for k, t in enumerate(ts.themes) if k not in (i, j)]
        return ThemeSet.of(rest + [merged])

    def _split_largest(self, ts: ThemeSet, evidence: Sequence[Chunk]) -> ThemeSet:
        if not ts.themes:
            return ts
        largest = max(ts.themes, key=lambda t: t.frequency)
        sub = [c for c in evidence if c.post_id in set(largest.supporting_post_ids)]
        if len(sub) < 4:
            return ts
        split = self._cluster(sub, n_topics=2)
        rest = [t for t in ts.themes if t.id != largest.id]
        return ThemeSet.of(rest + split.themes)

    def _add_emerging(self, ts: ThemeSet, evidence: Sequence[Chunk]) -> ThemeSet:
        post_kw: dict[str, set[str]] = {}
        chunks_by_post: dict[str, list[Chunk]] = {}
        for c in evidence:
            chunks_by_post.setdefault(c.post_id, []).append(c)
            for t in set(_tokens(c.text)):
                post_kw.setdefault(t, set()).add(c.post_id)
        covered = {kw for theme in ts.themes for kw in theme.keywords}
        rare = [kw for kw, ps in post_kw.items()
                if 1 <= len(ps) <= EMERGING_MAX_FREQUENCY and kw not in covered]
        if not rare:
            return ts

        def _salience(kw: str) -> int:
            # An emerging signal is worth surfacing if it is an issue (negative/critical)
            # or an explicit request, not just any rare word.
            score = 0
            for pid in post_kw[kw]:
                blob = " ".join(c.text for c in chunks_by_post.get(pid, []))
                toks = set(_tokens(blob))
                if toks & _CRITICAL:
                    score += 3
                if _sentiment(blob) in (Sentiment.NEGATIVE, Sentiment.MIXED):
                    score += 2
                if toks & _REQUEST:
                    score += 1
            return score

        rare.sort(key=lambda kw: (-_salience(kw), len(post_kw[kw]), kw))
        added: list[Theme] = []
        used_posts: set[str] = set()
        for kw in rare:
            if len(added) >= 3 or _salience(kw) == 0:
                break
            if post_kw[kw] & used_posts:
                continue
            cluster = [c for c in evidence if kw in set(_tokens(c.text))]
            theme = self._theme_from_cluster(kw, cluster)
            theme.is_emerging = True
            added.append(theme)
            used_posts |= post_kw[kw]
        return ThemeSet.of(list(ts.themes) + added)

    def evaluate(self, evidence: Sequence[Chunk], candidate: ThemeSet) -> ThoughtScore:
        if not candidate.themes:
            return ThoughtScore(0.0, 0.0, 0.0, 0.0)
        # Coherence: mean pairwise keyword Jaccard *between* themes should be LOW (distinct),
        # so coherence = 1 - mean_inter_similarity, clipped.
        sims = []
        for i in range(len(candidate.themes)):
            for j in range(i + 1, len(candidate.themes)):
                sims.append(_jaccard(set(candidate.themes[i].keywords),
                                     set(candidate.themes[j].keywords)))
        coherence = 1.0 - (sum(sims) / len(sims) if sims else 0.0)
        # Coverage: fraction of evidence posts represented by some theme.
        all_posts = {c.post_id for c in evidence}
        covered = {pid for t in candidate.themes for pid in t.supporting_post_ids}
        coverage = len(covered & all_posts) / len(all_posts) if all_posts else 0.0
        # Grounding: fraction of themes with at least one supporting post.
        grounding = sum(1 for t in candidate.themes if t.is_grounded) / len(candidate.themes)
        # Emerging coverage: fraction of rare keywords surfaced by some theme.
        post_kw: dict[str, set[str]] = {}
        for c in evidence:
            for t in set(_tokens(c.text)):
                post_kw.setdefault(t, set()).add(c.post_id)
        rare = {kw for kw, ps in post_kw.items() if 1 <= len(ps) <= EMERGING_MAX_FREQUENCY}
        surfaced = {kw for t in candidate.themes for kw in t.keywords} & rare
        emerging_coverage = len(surfaced) / len(rare) if rare else 1.0
        return ThoughtScore(round(coherence, 4), round(coverage, 4),
                            round(grounding, 4), round(emerging_coverage, 4))


class LLMSynthesisModel:
    """Production synthesizer that prompts an LLM and parses JSON candidates."""

    def __init__(self, llm: LLMClient, product_name: str) -> None:
        self._llm = llm
        self._product = product_name

    @staticmethod
    def _evidence_block(evidence: Sequence[Chunk], limit: int = 80) -> str:
        return "\n".join(f"{c.post_id} :: {c.text[:200]}" for c in list(evidence)[:limit])

    def _to_theme(self, raw: dict) -> Theme:
        post_ids = [str(p) for p in raw.get("supporting_post_ids", [])]
        return Theme(
            id=stable_id("llm", raw.get("title", ""), *post_ids),
            title=raw.get("title", "Untitled"), summary=raw.get("summary", ""),
            sentiment=Sentiment(raw.get("sentiment", "neutral")),
            severity=Severity(raw.get("severity", "low")),
            supporting_post_ids=post_ids, frequency=len(set(post_ids)),
            is_emerging=bool(raw.get("is_emerging", False)),
            confidence=float(raw.get("confidence", 0.6)),
            keywords=[str(k) for k in raw.get("keywords", [])],
        )

    def propose(self, evidence: Sequence[Chunk], parent: ThemeSet, n_children: int) -> list[ThemeSet]:
        user = prompts.PROPOSE.format(
            product=self._product, evidence=self._evidence_block(evidence),
            current=[t.title for t in parent.themes] or "(empty)", n=n_children)
        data = self._llm.complete_json(prompts.SYSTEM, user, max_tokens=2048)
        out: list[ThemeSet] = []
        for cand in (data if isinstance(data, list) else [data]):
            themes = [self._to_theme(t) for t in cand.get("themes", [])]
            out.append(ThemeSet.of(themes))
        return out or [parent]

    def evaluate(self, evidence: Sequence[Chunk], candidate: ThemeSet) -> ThoughtScore:
        user = prompts.EVALUATE.format(
            product=self._product,
            post_ids=sorted({c.post_id for c in evidence}),
            candidate=[{"title": t.title, "supporting_post_ids": t.supporting_post_ids,
                        "is_emerging": t.is_emerging} for t in candidate.themes])
        d = self._llm.complete_json(prompts.SYSTEM, user, max_tokens=512)
        return ThoughtScore(
            float(d.get("coherence", 0.0)), float(d.get("coverage", 0.0)),
            float(d.get("grounding", 0.0)), float(d.get("emerging_coverage", 0.0)))
