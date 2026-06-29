# PulseAgent Architecture

PulseAgent is a multi-agent system that continuously monitors public product feedback
(Reddit, X), synthesizes recurring **and emerging** themes with a Tree-of-Thoughts
engine, and delivers concise, source-grounded digests to product managers (PMs) over
WhatsApp. It is designed around two cooperating loops, six specialized agents, a
defense-in-depth guardrail stack, and an explicit "resolving" state for reconciling
short-term spikes with long-term patterns.

## 1. Two loops

```
        ┌──────────────────────── Loop 1: Scheduled Ingestion ────────────────────────┐
        │                                                                              │
 cron ─▶ Orchestrator ─▶ Collector ─▶ Retriever ─▶ Proposer ─▶ Evaluator ─▶ Communicator ─▶ PM (WhatsApp)
        │   (plan)        (fetch)      (chunk,       (ToT        (ground,      (render,                  │
        │                              embed,        beam        reconcile,    moderate,                 │
        │                              index)        search)     persist)      deliver)                  │
        └──────────────────────────────────────────────────────────────────────────────────────────────┘
                                              │ shared vector store +
                                              │ theme store (long-term memory)
        ┌──────────────────────── Loop 2: On-demand PM Chat ──────────────────────────┐
        │                                                                              │
 PM ───▶ Orchestrator ─▶ Retriever ─▶ Proposer ─▶ Communicator ─▶ PM                   │
 query  │   (plan)        (semantic    (ToT over   (answer)                            │
        │                 retrieve)    retrieved)                                       │
        └──────────────────────────────────────────────────────────────────────────────┘
```

* **Loop 1 (ingestion)** runs on a schedule. It collects new posts, indexes them into the
  vector store, synthesizes themes, evaluates and reconciles them against long-term
  memory, and pushes a digest.
* **Loop 2 (chat)** is interactive. A PM asks a question; PulseAgent retrieves the most
  relevant evidence from the same store and synthesizes a focused answer on demand.

Both loops drive the **same agent instances**. Business logic is framework-agnostic, so a
dependency-free Python runner and a LangGraph `StateGraph` produce identical behavior.

## 2. The six agents

| Agent | Responsibility | Key guardrails |
|-------|----------------|----------------|
| **Orchestrator / Planner** | Plans the run, starts timing, loads rolling volume baseline, records volume. | — |
| **Collector** | Fetches public posts from the configured source; normalizes to `Post`. | L1 validation, L5 rate-limit + API-failure fallback |
| **Retriever** | Chunks posts, scrubs PII, embeds, indexes, and runs semantic retrieval. | L2 PII scrub |
| **Proposer** | Runs Tree-of-Thoughts synthesis to produce candidate theme sets. | — |
| **Evaluator** | Enforces grounding, reconciles conflicts vs. long-term memory, persists themes. | L3 grounding |
| **Communicator** | Renders the digest, checks faithfulness, moderates, flags, and delivers. | L4 faithfulness, L6 moderation |

## 3. Tree-of-Thoughts synthesis (the core)

Instead of one-shot clustering, the Proposer explores the space of *candidate theme sets*
with **beam search**:

* A **thought** is a candidate clustering of the evidence into themes.
* At each **depth**, every beam node is expanded into `branching_factor` children via
  refine / merge / split / **add-emerging** operations.
* Each candidate is scored on four axes — **coherence, coverage, grounding, emerging
  coverage** — combined into one objective.
* **Beam selection reserves one slot for emerging signals.** Of `beam_width` slots,
  `reserved_emerging_slots` are filled by the candidates with the highest *emerging
  coverage* rather than the highest overall score.

Defaults: `beam_width=3`, `depth=3`, `branching_factor=3`, `reserved_emerging_slots=1`.

> **Why the reserved slot matters.** High-volume complaints (crashes, login) dominate any
> score that rewards coverage, so a naive beam prunes away the one-or-two-post signals —
> exactly the early warnings PMs most need (a security charge, an accessibility
> regression). Reserving a slot guarantees those candidates survive pruning.

The demo ships a deterministic `HeuristicSynthesisModel` (keyword clustering with a light
stemmer, a generic-term filter, and salience-aware emerging detection) so the pipeline is
fully reproducible offline. The production `LLMSynthesisModel` performs the same
propose/evaluate contract through an LLM.

## 4. Guardrails (defense in depth)

| # | Layer | Stage |
|---|-------|-------|
| 1 | Input validation / source filtering | Collector |
| 2 | PII scrubbing (redact email/phone, keep public @handles) | Retriever (ingest) |
| 3 | Grounding requirement (drop themes with no supporting post) | Evaluator |
| 4 | Digest faithfulness / hallucination check | Communicator |
| 5 | Rate limiting + API-failure fallback (token bucket, graceful degrade) | Collector / Delivery |
| 6 | Outbound content moderation | Communicator |

## 5. Conflict resolution — the "resolving" state

When a freshly synthesized theme materially disagrees with the stored long-term view of
the same topic (sentiment flip, or a severity drop of two levels or more), PulseAgent does
**not** silently overwrite history. It transitions the run to a `resolving` state: it keeps
the more severe view, prefixes the theme with `[resolving]`, and surfaces the disagreement
for human awareness. This preserves PM trust as signals evolve.

## 6. Evaluation — eight metrics with targets

`theme_coherence`, `coverage`, `emerging_theme_recall`, `source_grounding`,
`digest_faithfulness`, `retrieval_relevance`, `latency_seconds` (lower is better), and
`pm_rated_usefulness`. Targets are configurable; defaults live in `constants.py` and the
offline run writes a full report to `data/eval/evaluation_results.json`.

## 7. Human-intervention triggers (six)

A run is routed to human review when any of these fire:

1. **Low synthesis confidence** (below threshold)
2. **Unresolved conflicting signals** (resolving state)
3. **Sensitive content detected** (moderation modified output)
4. **Source API failure / anomaly**
5. **Abnormal volume spike** (batch volume ≫ rolling average)
6. **PM-requested review**

Triggers 1, 3, and 4 are *hard*: they force a `NEEDS_HUMAN` status and a review banner on
the digest rather than an autonomous, confident delivery.

## 8. Extensibility

Every external dependency sits behind a Protocol with a swappable implementation, selected
in one place (`factory.py`) from configuration:

* **LLM** — mock ⇄ Anthropic
* **Embeddings** — hashing ⇄ OpenAI
* **Vector store** — in-memory ⇄ pgvector ⇄ Pinecone
* **Collector** — fixture ⇄ Reddit ⇄ X
* **Delivery** — console ⇄ WhatsApp
* **Engine** — Python runner ⇄ LangGraph

Real-provider modules import their SDKs lazily, so the package imports cleanly with zero
optional dependencies installed.
