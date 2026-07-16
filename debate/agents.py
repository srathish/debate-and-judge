"""Debate agents (Debater, Judge, Refuter) and the data types they produce.

The Judge and Refuter both parse model output defensively: unparseable JSON,
missing keys, and out-of-range scores never raise, they fall back to safe
defaults so a malformed response degrades gracefully instead of crashing a run.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .client import LLMClient

SIDES = ("pro", "con")
DIMENSIONS = ("evidence", "logic", "rebuttal")
FALLBACK_SCORE = 1
NO_RATIONALE = "(no rationale provided)"


# --- Data types ----------------------------------------------------------

@dataclass(frozen=True)
class Argument:
    """One debater's contribution in a single round."""

    side: str
    round: int
    text: str


@dataclass(frozen=True)
class SideScore:
    """A judge's rubric scores (1–5) and one-line rationales for one side."""

    evidence: int
    logic: int
    rebuttal: int
    evidence_rationale: str
    logic_rationale: str
    rebuttal_rationale: str

    @property
    def total(self) -> int:
        return self.evidence + self.logic + self.rebuttal


@dataclass(frozen=True)
class Verdict:
    """The full scorecard for a debate. The winner is derived from the scores."""

    pro: SideScore
    con: SideScore
    summary: str

    @property
    def winner(self) -> str:
        return decide_winner(self.pro, self.con)


@dataclass(frozen=True)
class RefuterVote:
    """One refuter's verdict on whether a claim was refuted."""

    index: int
    refuted: bool
    reasoning: str


def decide_winner(pro: SideScore, con: SideScore) -> str:
    """Higher total wins; ties break on rebuttal, then evidence, else ``"tie"``."""
    for pro_value, con_value in (
        (pro.total, con.total),
        (pro.rebuttal, con.rebuttal),
        (pro.evidence, con.evidence),
    ):
        if pro_value != con_value:
            return "pro" if pro_value > con_value else "con"
    return "tie"


# --- Prompt construction --------------------------------------------------

def render_arguments(arguments: list[Argument]) -> str:
    """Render the transcript-so-far for inclusion in a prompt."""
    if not arguments:
        return "(no arguments yet — you open the debate)"
    return "\n\n".join(
        f"[Round {arg.round} — {arg.side.upper()}] {arg.text}" for arg in arguments
    )


_DEBATER_SYSTEM = (
    "You are a skilled, intellectually honest debater arguing the {side} side of "
    "a proposition. Argue persuasively but never invent statistics or studies. "
    "Rebut your opponent directly and concede minor points when it strengthens "
    "your overall case."
)


def _debater_prompt(claim: str, side: str, arguments: list[Argument], round_number: int) -> str:
    return (
        f'Claim under debate: "{claim}"\n'
        f"You are arguing the {side.upper()} side. This is round {round_number}.\n\n"
        f"Transcript so far:\n{render_arguments(arguments)}\n\n"
        "Instructions:\n"
        "- Make the strongest case for your side in 4-6 sentences.\n"
        "- If the opponent has already spoken, open by rebutting their most "
        "recent argument, then advance your own.\n"
        "- Ground claims in concrete evidence or reasoning; do not merely assert.\n"
        "Respond with your argument only — no preamble."
    )


_JUDGE_SYSTEM = (
    "You are an impartial debate judge. Score strictly on the rubric, ignore "
    "rhetoric and style, and never let your own opinion of the claim affect the "
    "scores. Output only valid JSON."
)


def _judge_prompt(claim: str, arguments: list[Argument]) -> str:
    return (
        f'You are judging a debate on the claim:\n"{claim}"\n\n'
        f"Full transcript:\n{render_arguments(arguments)}\n\n"
        "Score each side from 1 to 5 on three dimensions: evidence (specificity "
        "and quality of support), logic (soundness of reasoning), and rebuttal "
        "(how well the side answered its opponent).\n\n"
        "Respond with STRICT JSON and nothing else, in exactly this shape:\n"
        "{\n"
        '  "pro": {"evidence": int, "evidence_rationale": str, "logic": int, '
        '"logic_rationale": str, "rebuttal": int, "rebuttal_rationale": str},\n'
        '  "con": {"evidence": int, "evidence_rationale": str, "logic": int, '
        '"logic_rationale": str, "rebuttal": int, "rebuttal_rationale": str},\n'
        '  "summary": "one or two sentences naming the stronger side and why"\n'
        "}\n"
        "Each rationale must be a single sentence."
    )


_REFUTER_SYSTEM = (
    "You are a rigorous fact-checker. You try to refute claims by finding "
    "factual errors, logical fallacies, or missing context. Mark a claim refuted "
    "only when you have a specific, defensible reason — vague doubt is not "
    "enough. Reply with strict JSON."
)


def _refuter_prompt(claim: str) -> str:
    return (
        f'Attempt to refute this claim:\n"{claim}"\n\n'
        "Respond with STRICT JSON and nothing else:\n"
        '{"refuted": true or false, "reasoning": "one or two sentences"}'
    )


# --- Agents ---------------------------------------------------------------

class Debater:
    """Argues one side across rounds, always seeing the transcript so far."""

    def __init__(self, side: str, client: LLMClient) -> None:
        if side not in SIDES:
            raise ValueError(f"side must be one of {SIDES}, got {side!r}")
        self.side = side
        self._client = client

    def argue(self, claim: str, arguments: list[Argument], round_number: int) -> Argument:
        text = self._client.complete(
            _DEBATER_SYSTEM.format(side=self.side),
            _debater_prompt(claim, self.side, arguments, round_number),
            tag=f"debate:{self.side}:{round_number}",
        )
        return Argument(side=self.side, round=round_number, text=text.strip())


class Judge:
    """Scores a completed debate against a fixed rubric."""

    def __init__(self, client: LLMClient) -> None:
        self._client = client

    def score(self, claim: str, arguments: list[Argument]) -> Verdict:
        text = self._client.complete(
            _JUDGE_SYSTEM, _judge_prompt(claim, arguments), tag="judge"
        )
        data = _extract_json(text)
        return Verdict(
            pro=_side_score(data.get("pro")),
            con=_side_score(data.get("con")),
            summary=_clean_text(data.get("summary"), "(no summary provided)"),
        )


class Refuter:
    """One panel member that tries to refute a claim and returns a vote."""

    def __init__(self, client: LLMClient, index: int = 0) -> None:
        self._client = client
        self.index = index

    def refute(self, claim: str) -> RefuterVote:
        text = self._client.complete(
            _REFUTER_SYSTEM, _refuter_prompt(claim), tag=f"refute:{self.index}"
        )
        data = _extract_json(text)
        return RefuterVote(
            index=self.index,
            refuted=_coerce_bool(data.get("refuted")),
            reasoning=_clean_text(data.get("reasoning"), "(no reasoning provided)"),
        )


# --- Defensive parsing helpers -------------------------------------------

def _extract_json(text: str) -> dict[str, Any]:
    """Pull the outermost JSON object out of ``text`` (tolerating prose/fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _side_score(data: Any) -> SideScore:
    data = data if isinstance(data, dict) else {}
    return SideScore(
        evidence=_coerce_score(data.get("evidence")),
        logic=_coerce_score(data.get("logic")),
        rebuttal=_coerce_score(data.get("rebuttal")),
        evidence_rationale=_clean_text(data.get("evidence_rationale"), NO_RATIONALE),
        logic_rationale=_clean_text(data.get("logic_rationale"), NO_RATIONALE),
        rebuttal_rationale=_clean_text(data.get("rebuttal_rationale"), NO_RATIONALE),
    )


def _coerce_score(value: Any) -> int:
    """Return an int in [1, 5]; non-numeric or missing values fall back to 1."""
    try:
        score = int(value)
    except (TypeError, ValueError):
        return FALLBACK_SCORE
    return max(1, min(5, score))


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "refuted", "1"}
    return False


def _clean_text(value: Any, default: str) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return default
