"""debate-and-judge: adversarial verification for LLM outputs.

Two debaters argue opposing sides of a claim across rounds, a rubric-driven
judge scores the transcript, and a separate refuter-panel mode fact-checks a
single claim by majority vote.
"""
from __future__ import annotations

from .agents import (
    Argument,
    Debater,
    Judge,
    Refuter,
    RefuterVote,
    SideScore,
    Verdict,
    decide_winner,
)
from .client import (
    AnthropicClient,
    LLMClient,
    LLMError,
    MockClient,
    build_mock_client,
)
from .engine import (
    DebateResult,
    Round,
    VerificationResult,
    run_debate,
    verify_claim,
)

__all__ = [
    "Argument",
    "Debater",
    "Judge",
    "Refuter",
    "RefuterVote",
    "SideScore",
    "Verdict",
    "decide_winner",
    "AnthropicClient",
    "LLMClient",
    "LLMError",
    "MockClient",
    "build_mock_client",
    "DebateResult",
    "Round",
    "VerificationResult",
    "run_debate",
    "verify_claim",
]
