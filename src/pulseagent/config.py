"""Configuration.

Settings are immutable dataclasses loaded from environment variables (12-factor style)
with sensible defaults. The default profile is ``demo`` — it wires only offline,
dependency-free providers so the whole pipeline runs end-to-end with zero credentials.
Switch to ``production`` and set the relevant ``PULSEAGENT_*`` variables to use real
providers (Anthropic, pgvector/Pinecone, Reddit/X, WhatsApp).

Environment variables use the ``PULSEAGENT_`` prefix, e.g. ``PULSEAGENT_LLM_PROVIDER``.
Secrets are read from the environment only and never logged.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from typing import Optional

from . import constants as C
from .exceptions import ConfigError

_PREFIX = "PULSEAGENT_"


def _env(key: str, default: Optional[str] = None) -> Optional[str]:
    return os.environ.get(_PREFIX + key, default)


def _env_int(key: str, default: int) -> int:
    raw = _env(key)
    return int(raw) if raw not in (None, "") else default


def _env_float(key: str, default: float) -> float:
    raw = _env(key)
    return float(raw) if raw not in (None, "") else default


def _env_bool(key: str, default: bool) -> bool:
    raw = _env(key)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True, slots=True)
class ToTConfig:
    beam_width: int = C.TOT_BEAM_WIDTH
    depth: int = C.TOT_DEPTH
    branching_factor: int = C.TOT_BRANCHING_FACTOR
    reserved_emerging_slots: int = C.TOT_RESERVED_EMERGING_SLOTS

    def validate(self) -> None:
        if self.beam_width < 1 or self.branching_factor < 1 or self.depth < 1:
            raise ConfigError("ToT beam_width, branching_factor and depth must all be >= 1")
        if self.reserved_emerging_slots >= self.beam_width:
            raise ConfigError("reserved_emerging_slots must be < beam_width")


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    top_k: int = C.RETRIEVAL_TOP_K
    min_score: float = C.RETRIEVAL_MIN_SCORE
    embedding_dim: int = C.EMBEDDING_DIM
    chunk_max_chars: int = C.CHUNK_MAX_CHARS
    chunk_overlap_chars: int = C.CHUNK_OVERLAP_CHARS


@dataclass(frozen=True, slots=True)
class GuardrailConfig:
    enable_pii_scrub: bool = True
    enable_moderation: bool = True
    require_grounding: bool = True
    enable_faithfulness_check: bool = True
    max_calls_per_minute: int = 60     # outbound rate budget (collectors + delivery)
    low_confidence_threshold: float = C.LOW_CONFIDENCE_THRESHOLD
    volume_spike_ratio: float = C.VOLUME_SPIKE_RATIO


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Selects concrete implementations. See factory.py for the wiring."""
    llm: str = "mock"               # mock | anthropic
    embeddings: str = "hashing"     # hashing | openai
    vector_store: str = "memory"    # memory | pgvector | pinecone
    collector: str = "fixture"      # fixture | reddit | x
    delivery: str = "console"       # console | whatsapp
    engine: str = "python"          # python | langgraph (orchestration runtime)


@dataclass(frozen=True, slots=True)
class Secrets:
    """Credentials, read from the environment. Never logged or serialized."""
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-sonnet-4-6"
    openai_api_key: Optional[str] = None
    reddit_client_id: Optional[str] = None
    reddit_client_secret: Optional[str] = None
    reddit_user_agent: str = "pulseagent/1.0"
    x_bearer_token: Optional[str] = None
    pinecone_api_key: Optional[str] = None
    pinecone_index: str = "pulseagent"
    pgvector_dsn: Optional[str] = None
    whatsapp_token: Optional[str] = None
    whatsapp_phone_id: Optional[str] = None
    whatsapp_to: Optional[str] = None


@dataclass(frozen=True, slots=True)
class Settings:
    profile: str = "demo"
    product_name: str = "Acme App"
    subreddits: tuple[str, ...] = ("acmeapp",)
    x_query: str = "acme app"
    window_label: str = "last 24h"
    fixture_path: str = "data/samples"
    theme_store_path: str = "data/theme_store.json"
    vector_store_path: str = "data/vector_store.json"
    log_level: str = "INFO"
    log_json: bool = False
    metric_targets: dict[str, float] = field(default_factory=lambda: dict(C.DEFAULT_METRIC_TARGETS))

    providers: ProviderConfig = field(default_factory=ProviderConfig)
    tot: ToTConfig = field(default_factory=ToTConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    guardrails: GuardrailConfig = field(default_factory=GuardrailConfig)
    secrets: Secrets = field(default_factory=Secrets)

    def validate(self) -> None:
        self.tot.validate()
        if self.providers.llm == "anthropic" and not self.secrets.anthropic_api_key:
            raise ConfigError("LLM provider 'anthropic' requires PULSEAGENT_ANTHROPIC_API_KEY")
        if self.providers.vector_store == "pinecone" and not self.secrets.pinecone_api_key:
            raise ConfigError("vector_store 'pinecone' requires PULSEAGENT_PINECONE_API_KEY")
        if self.providers.vector_store == "pgvector" and not self.secrets.pgvector_dsn:
            raise ConfigError("vector_store 'pgvector' requires PULSEAGENT_PGVECTOR_DSN")
        if self.providers.delivery == "whatsapp" and not (
            self.secrets.whatsapp_token and self.secrets.whatsapp_phone_id and self.secrets.whatsapp_to):
            raise ConfigError("delivery 'whatsapp' requires WHATSAPP token, phone id and recipient")


def _production_overrides() -> ProviderConfig:
    return ProviderConfig(
        llm=_env("LLM_PROVIDER", "anthropic"),
        embeddings=_env("EMBEDDING_PROVIDER", "openai"),
        vector_store=_env("VECTOR_STORE", "pgvector"),
        collector=_env("COLLECTOR", "reddit"),
        delivery=_env("DELIVERY", "whatsapp"),
        engine=_env("ENGINE", "langgraph"),
    )


def load_settings() -> Settings:
    """Build :class:`Settings` from the environment and validate it."""
    profile = _env("PROFILE", "demo")

    if profile == "production":
        providers = _production_overrides()
    else:
        providers = ProviderConfig(
            llm=_env("LLM_PROVIDER", "mock"),
            embeddings=_env("EMBEDDING_PROVIDER", "hashing"),
            vector_store=_env("VECTOR_STORE", "memory"),
            collector=_env("COLLECTOR", "fixture"),
            delivery=_env("DELIVERY", "console"),
            engine=_env("ENGINE", "python"),
        )

    secrets = Secrets(
        anthropic_api_key=_env("ANTHROPIC_API_KEY"),
        anthropic_model=_env("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        openai_api_key=_env("OPENAI_API_KEY"),
        reddit_client_id=_env("REDDIT_CLIENT_ID"),
        reddit_client_secret=_env("REDDIT_CLIENT_SECRET"),
        reddit_user_agent=_env("REDDIT_USER_AGENT", "pulseagent/1.0"),
        x_bearer_token=_env("X_BEARER_TOKEN"),
        pinecone_api_key=_env("PINECONE_API_KEY"),
        pinecone_index=_env("PINECONE_INDEX", "pulseagent"),
        pgvector_dsn=_env("PGVECTOR_DSN"),
        whatsapp_token=_env("WHATSAPP_TOKEN"),
        whatsapp_phone_id=_env("WHATSAPP_PHONE_ID"),
        whatsapp_to=_env("WHATSAPP_TO"),
    )

    tot = ToTConfig(
        beam_width=_env_int("TOT_BEAM_WIDTH", C.TOT_BEAM_WIDTH),
        depth=_env_int("TOT_DEPTH", C.TOT_DEPTH),
        branching_factor=_env_int("TOT_BRANCHING_FACTOR", C.TOT_BRANCHING_FACTOR),
        reserved_emerging_slots=_env_int("TOT_RESERVED_EMERGING_SLOTS", C.TOT_RESERVED_EMERGING_SLOTS),
    )
    retrieval = RetrievalConfig(
        top_k=_env_int("RETRIEVAL_TOP_K", C.RETRIEVAL_TOP_K),
        min_score=_env_float("RETRIEVAL_MIN_SCORE", C.RETRIEVAL_MIN_SCORE),
        embedding_dim=_env_int("EMBEDDING_DIM", C.EMBEDDING_DIM),
    )
    guardrails = GuardrailConfig(
        enable_pii_scrub=_env_bool("ENABLE_PII_SCRUB", True),
        enable_moderation=_env_bool("ENABLE_MODERATION", True),
        require_grounding=_env_bool("REQUIRE_GROUNDING", True),
        enable_faithfulness_check=_env_bool("ENABLE_FAITHFULNESS_CHECK", True),
        max_calls_per_minute=_env_int("MAX_CALLS_PER_MINUTE", 60),
    )

    subs = _env("SUBREDDITS")
    settings = Settings(
        profile=profile,
        product_name=_env("PRODUCT_NAME", "Acme App"),
        subreddits=tuple(s.strip() for s in subs.split(",")) if subs else ("acmeapp",),
        x_query=_env("X_QUERY", "acme app"),
        window_label=_env("WINDOW_LABEL", "last 24h"),
        fixture_path=_env("FIXTURE_PATH", "data/samples"),
        theme_store_path=_env("THEME_STORE_PATH", "data/theme_store.json"),
        vector_store_path=_env("VECTOR_STORE_PATH", "data/vector_store.json"),
        log_level=_env("LOG_LEVEL", "INFO"),
        log_json=_env_bool("LOG_JSON", False),
        providers=providers, tot=tot, retrieval=retrieval,
        guardrails=guardrails, secrets=secrets,
    )
    settings.validate()
    return settings


def demo_settings(**overrides) -> Settings:
    """Convenience for tests and the demo script: a validated offline profile."""
    s = Settings()
    if overrides:
        s = replace(s, **overrides)
    s.validate()
    return s
