# Minimal image for the production stack. The demo runs without Docker (just `make demo`).
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY pyproject.toml requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY src ./src
COPY scripts ./scripts
COPY data ./data
COPY config ./config
RUN pip install --no-cache-dir -e .

# Default: run one ingestion cycle. Override CMD for the chat loop or a scheduler.
CMD ["python", "scripts/run_ingestion.py"]
