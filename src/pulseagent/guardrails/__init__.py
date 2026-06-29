"""Guardrail layers mapped to pipeline stages (see docs/architecture.md):

1. input validation / source filtering  -> validation.validate_posts (Collector)
2. PII scrubbing                         -> pii.scrub_text          (Retriever ingest)
3. grounding requirement                 -> grounding.enforce       (Proposer/Evaluator)
4. digest faithfulness check             -> grounding.check_faithfulness (Communicator)
5. rate limiting + API fallback          -> rate_limit.RateLimiter  (Collector/Delivery)
6. content moderation                    -> moderation.moderate     (Communicator)
"""
from .pii import scrub_text
from .moderation import moderate
from .grounding import enforce_grounding, check_faithfulness
from .rate_limit import RateLimiter
from .validation import validate_posts

__all__ = ["scrub_text", "moderate", "enforce_grounding", "check_faithfulness",
           "RateLimiter", "validate_posts"]
