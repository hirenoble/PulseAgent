# PulseAgent developer tasks. The demo target runs fully offline (no credentials).
PY ?= python3
export PYTHONPATH := src

.PHONY: help install install-prod demo ingest chat seed eval test lint typecheck clean

help:
	@echo "make install      - install core (offline demo) deps"
	@echo "make install-prod - install full production stack"
	@echo "make demo         - run an end-to-end ingestion on sample data (offline)"
	@echo "make chat Q='...'  - run the PM chat loop (seed/ingest first)"
	@echo "make seed         - populate the vector store without delivering"
	@echo "make eval         - run the evaluation harness, write data/eval/evaluation_results.json"
	@echo "make test         - run the unit + integration tests"
	@echo "make lint         - ruff lint"
	@echo "make clean        - remove runtime artifacts and caches"

install:
	$(PY) -m pip install -e .

install-prod:
	$(PY) -m pip install -e ".[prod,dev]"

demo: ingest

ingest:
	$(PY) scripts/run_ingestion.py

chat:
	$(PY) scripts/run_chat.py "$(Q)"

seed:
	$(PY) scripts/seed_vector_store.py

eval:
	$(PY) scripts/run_eval.py

test:
	$(PY) -m unittest discover -s tests -p "test_*.py"

lint:
	ruff check src tests

typecheck:
	mypy src/pulseagent

clean:
	rm -rf data/outputs data/theme_store.json data/volume_history.json data/vector_store.json
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .mypy_cache *.egg-info src/*.egg-info
