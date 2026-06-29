"""Composition root.

Builds the object graph (providers -> services -> agents -> runner) from a validated
:class:`~pulseagent.config.Settings`. This is the *only* place concrete provider classes
are chosen, so swapping a backend never touches business logic.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .config import Settings
from .conflict import ConflictResolver
from .evaluation.evaluator import Evaluator
from .guardrails.rate_limit import RateLimiter
from .intervention import InterventionMonitor
from .retrieval.retriever import Retriever
from .synthesis.synth_models import HeuristicSynthesisModel, LLMSynthesisModel
from .synthesis.tree_of_thoughts import TreeOfThoughts
from .theme_store import ThemeStore

from .agents import (CollectorAgent, CommunicatorAgent, EvaluatorAgent,
                     OrchestratorAgent, ProposerAgent, RetrieverAgent)
from .graph.runner import PythonPipelineRunner


@dataclass
class Container:
    settings: Settings
    orchestrator: OrchestratorAgent
    collector: CollectorAgent
    retriever: RetrieverAgent
    proposer: ProposerAgent
    evaluator: EvaluatorAgent
    communicator: CommunicatorAgent
    evaluator_service: Evaluator
    retriever_service: Retriever
    runner: PythonPipelineRunner


def _build_llm(s: Settings):
    if s.providers.llm == "anthropic":
        from .llm.anthropic_client import AnthropicLLM
        return AnthropicLLM(s.secrets.anthropic_api_key, s.secrets.anthropic_model)
    from .llm.mock_client import MockLLM
    return MockLLM()


def _build_embedder(s: Settings):
    if s.providers.embeddings == "openai":
        from .embeddings.openai_embeddings import OpenAIEmbedder
        return OpenAIEmbedder(s.secrets.openai_api_key)
    from .embeddings.hashing import HashingEmbedder
    return HashingEmbedder(dim=s.retrieval.embedding_dim)


def _build_vector_store(s: Settings):
    kind = s.providers.vector_store
    if kind == "pgvector":
        from .vectorstore.pgvector_store import PgVectorStore
        return PgVectorStore(s.secrets.pgvector_dsn, dim=s.retrieval.embedding_dim)
    if kind == "pinecone":
        from .vectorstore.pinecone_store import PineconeStore
        return PineconeStore(s.secrets.pinecone_api_key, s.secrets.pinecone_index,
                             dim=s.retrieval.embedding_dim)
    from .vectorstore.memory import MemoryVectorStore
    return MemoryVectorStore(persist_path=s.vector_store_path)


def _build_collector(s: Settings):
    kind = s.providers.collector
    if kind == "reddit":
        from .collectors.reddit_collector import RedditCollector
        return RedditCollector(s.secrets.reddit_client_id, s.secrets.reddit_client_secret,
                               s.secrets.reddit_user_agent, s.subreddits)
    if kind == "x":
        from .collectors.x_collector import XCollector
        return XCollector(s.secrets.x_bearer_token, s.x_query)
    from .collectors.fixture_collector import FixtureCollector
    return FixtureCollector(s.fixture_path)


def _build_delivery(s: Settings, rate_limiter: RateLimiter):
    if s.providers.delivery == "whatsapp":
        from .delivery.whatsapp import WhatsAppDelivery
        return WhatsAppDelivery(s.secrets.whatsapp_token, s.secrets.whatsapp_phone_id,
                                s.secrets.whatsapp_to, rate_limiter=rate_limiter)
    from .delivery.console import ConsoleDelivery
    return ConsoleDelivery()


def _build_synthesis_model(s: Settings, llm):
    if s.providers.llm == "anthropic":
        return LLMSynthesisModel(llm, s.product_name)
    return HeuristicSynthesisModel()


def build_container(settings: Settings) -> Container:
    settings.validate()
    rate_limiter = RateLimiter(settings.guardrails.max_calls_per_minute)

    llm = _build_llm(settings)
    embedder = _build_embedder(settings)
    store = _build_vector_store(settings)
    collector = _build_collector(settings)
    delivery = _build_delivery(settings, rate_limiter)

    retriever = Retriever(embedder, store, settings.retrieval)
    tot = TreeOfThoughts(_build_synthesis_model(settings, llm), settings.tot)
    resolver = ConflictResolver(settings.guardrails is not None)
    theme_store = ThemeStore(settings.theme_store_path)
    monitor = InterventionMonitor(settings.guardrails)
    evaluator_service = Evaluator(settings.metric_targets)

    orchestrator = OrchestratorAgent(settings)
    collector_agent = CollectorAgent(collector, rate_limiter)
    retriever_agent = RetrieverAgent(retriever, settings)
    proposer_agent = ProposerAgent(tot)
    evaluator_agent = EvaluatorAgent(settings, resolver, theme_store)
    communicator_agent = CommunicatorAgent(delivery, settings, monitor)

    runner = PythonPipelineRunner(
        orchestrator=orchestrator, collector=collector_agent, retriever=retriever_agent,
        proposer=proposer_agent, evaluator=evaluator_agent, communicator=communicator_agent)

    return Container(
        settings=settings, orchestrator=orchestrator, collector=collector_agent,
        retriever=retriever_agent, proposer=proposer_agent, evaluator=evaluator_agent,
        communicator=communicator_agent, evaluator_service=evaluator_service,
        retriever_service=retriever, runner=runner)
