# PulseAgent

**A multi-agent system that turns the noise of public product feedback into concise,
source-grounded digests for product managers.**

PulseAgent watches Reddit and X for what people are saying about your product,
synthesizes the recurring **and emerging** themes using a Tree-of-Thoughts reasoning
engine, reconciles them against what it has seen before, and delivers a short, trustworthy
digest to PMs over WhatsApp — flagging anything that needs a human's eyes.

> It runs **end-to-end out of the box with zero credentials**. The default `demo` profile
> uses a deterministic offline LLM, an in-process embedder and vector store, and bundled
> sample data, so you can see the whole pipeline work in one command.

---

## Why it exists

PMs drown in feedback. The signal that matters most is often the *quietest*: a handful of
posts about an unauthorized charge or a broken screen reader, buried under thousands of
"it crashes" complaints. PulseAgent is built to **surface those weak signals** without
losing the loud ones, and to never present a claim it cannot trace back to a real post.

## Highlights

- **Six specialized agents** — Orchestrator, Collector, Retriever, Proposer, Evaluator,
  Communicator — coordinated over **two loops** (scheduled ingestion + on-demand PM chat).
- **Tree-of-Thoughts synthesis** with beam search and a **reserved beam slot for emerging
  themes**, so sparse-but-important signals survive pruning.
- **Six guardrail layers** (validation, PII scrubbing, grounding, faithfulness, rate
  limiting, moderation) mapped to specific pipeline stages.
- **A "resolving" state** that reconciles short-term spikes with long-term patterns instead
  of silently overwriting history.
- **Eight evaluation metrics** with configurable targets, written to a JSON report.
- **Six human-intervention triggers** that route low-confidence or sensitive runs to review.
- **Swappable everything** — LLM, embeddings, vector store, collector, delivery, and even
  the orchestration engine (a dependency-free Python runner *or* LangGraph) are chosen from
  config in a single composition root.

See [`docs/architecture.md`](docs/architecture.md) for the full design.

## Quickstart (offline, no keys)

```bash
git clone https://github.com/hirenoble/PulseAgent.git pulseagent && cd pulseagent
python -m venv .venv && source .venv/bin/activate
pip install -e .            # core install: just numpy

make demo                   # run one ingestion cycle on the sample data
```

You'll see a rendered digest plus a run summary. To run the pieces individually:

```bash
make seed                                   # populate the vector store (Loop 1, no delivery)
make chat Q="why are people upset about login?"   # ask a question (Loop 2)
make eval                                   # write data/eval/evaluation_results.json
make test                                   # 32 unit + integration tests
```

Equivalent without `make`:

```bash
PYTHONPATH=src python scripts/run_ingestion.py
PYTHONPATH=src python scripts/run_chat.py "battery drain complaints?"
PYTHONPATH=src python -m unittest discover -s tests -p "test_*.py"
```

## Example output

```
*PulseAgent digest - Acme App* (last 24h)

*Complaints about 'crash'* [CRITICAL]
  4 post(s); top terms: crash, time, open, camera. Representative: "...crashes EVERY time I tap the camera..."
  sentiment: negative | posts: 4 | sources: 752fdd11..., 8f1bf165..., d8241ec6...

*Complaints about 'broken'* [HIGH]
  3 post(s); top terms: broken, login, sms. Representative: "...locked out... 2fa sms never shows up..."

*Mentions of 'widget'* [low] (emerging)
  1 post(s); top terms: widget, wish, home. Representative: "wish @AcmeApp had a home screen widget..."
```

The full sample is in [`data/samples/sample_digest_output.md`](data/samples/sample_digest_output.md);
the metric report is in [`data/eval/evaluation_results.json`](data/eval/evaluation_results.json).

## Going to production

Switch the profile and point each provider at a real backend via environment variables
(copy `.env.example` to `.env`):

```bash
pip install -e ".[prod]"     # anthropic, openai, pgvector, praw, httpx, langgraph, ...

export PULSEAGENT_PROFILE=production
export PULSEAGENT_LLM_PROVIDER=anthropic
export PULSEAGENT_EMBEDDING_PROVIDER=openai
export PULSEAGENT_VECTOR_STORE=pgvector
export PULSEAGENT_COLLECTOR=reddit
export PULSEAGENT_DELIVERY=whatsapp
export PULSEAGENT_ENGINE=langgraph
# ... plus the relevant API keys (see .env.example)

PYTHONPATH=src python scripts/run_ingestion.py
```

Or bring up Postgres+pgvector and run a cycle with Docker:

```bash
cp .env.example .env   # fill in your keys
docker compose up --build
```

## Configuration

All configuration is environment-driven (12-factor), prefixed `PULSEAGENT_`. The defaults
constitute the offline demo profile. The most important knobs:

| Variable | Default | Meaning |
|----------|---------|---------|
| `PULSEAGENT_PROFILE` | `demo` | `demo` (offline) or `production` |
| `PULSEAGENT_LLM_PROVIDER` | `mock` | `mock` \| `anthropic` |
| `PULSEAGENT_EMBEDDING_PROVIDER` | `hashing` | `hashing` \| `openai` |
| `PULSEAGENT_VECTOR_STORE` | `memory` | `memory` \| `pgvector` \| `pinecone` |
| `PULSEAGENT_COLLECTOR` | `fixture` | `fixture` \| `reddit` \| `x` |
| `PULSEAGENT_DELIVERY` | `console` | `console` \| `whatsapp` |
| `PULSEAGENT_ENGINE` | `python` | `python` \| `langgraph` |
| `PULSEAGENT_TOT_BEAM_WIDTH` | `3` | beam width (k) |
| `PULSEAGENT_TOT_RESERVED_EMERGING_SLOTS` | `1` | beam slots reserved for emerging themes |

A full reference lives in [`.env.example`](.env.example) and
[`config/default.yaml`](config/default.yaml).

## Repository layout

```
pulseagent/
├── src/pulseagent/
│   ├── agents/         # the six agents (orchestrator, collector, ... communicator)
│   ├── collectors/     # fixture | reddit | x
│   ├── embeddings/     # hashing (offline) | openai
│   ├── vectorstore/    # memory | pgvector | pinecone
│   ├── llm/            # mock | anthropic
│   ├── retrieval/      # chunking + retriever
│   ├── synthesis/      # tree_of_thoughts + synthesis models + prompts
│   ├── guardrails/     # validation, pii, grounding, faithfulness, rate_limit, moderation
│   ├── evaluation/     # metrics + evaluator (8 metrics)
│   ├── delivery/       # console | whatsapp + renderer
│   ├── graph/          # pipeline state, python runner, langgraph graphs
│   ├── conflict.py     # the "resolving" reconciliation logic
│   ├── intervention.py # six human-intervention triggers
│   ├── config.py       # env-driven settings + profiles
│   ├── constants.py    # tunable defaults in one place
│   ├── factory.py      # composition root (DI)
│   └── app.py          # run_ingestion() / run_chat()
├── scripts/            # run_ingestion, run_chat, seed_vector_store, run_eval
├── data/samples/       # bundled Reddit + X fixtures and a sample digest
├── data/eval/          # ground-truth themes + generated metric report
├── tests/              # unittest suite (offline)
├── docs/architecture.md
├── config/             # logging + reference default config
├── Dockerfile · docker-compose.yml · Makefile · pyproject.toml
```

## Design notes

- **Framework-agnostic agents.** The agents contain the business logic and operate on a
  shared `PipelineState`. The Python runner and the LangGraph graphs are two interchangeable
  drivers over the same agents, so you are never locked into a framework.
- **Lazy provider imports.** Every real integration imports its SDK *inside* the method that
  needs it, so `import pulseagent` works with no optional dependencies installed.
- **Determinism.** The offline embedder uses a stable content hash and the synthesis model
  is rule-based, so demo runs and tests are fully reproducible.
- **Secrets** are read from the environment only and never logged.

## Testing

```bash
make test     # or: PYTHONPATH=src python -m unittest discover -s tests -p "test_*.py"
```

Covers chunking, the Tree-of-Thoughts engine (including the reserved emerging slot),
guardrails, retrieval, the eight metrics, conflict resolution, and a full offline
end-to-end ingestion + chat run.

## License

MIT — see [`LICENSE`](LICENSE).
