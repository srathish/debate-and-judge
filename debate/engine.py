"""Orchestration: run a debate and verify a claim with a refuter panel."""
from __future__ import annotations

from dataclasses import dataclass

from .agents import Argument, Debater, Judge, Refuter, RefuterVote, Verdict
from .client import AnthropicClient, LLMClient


@dataclass(frozen=True)
class Round:
    """The pro and con arguments for a single round."""

    number: int
    pro: Argument
    con: Argument


@dataclass(frozen=True)
class DebateResult:
    claim: str
    rounds: tuple[Round, ...]
    verdict: Verdict

    @property
    def arguments(self) -> list[Argument]:
        """The flat transcript in speaking order (pro, con, pro, con, ...)."""
        ordered: list[Argument] = []
        for rnd in self.rounds:
            ordered.extend((rnd.pro, rnd.con))
        return ordered


@dataclass(frozen=True)
class VerificationResult:
    claim: str
    votes: tuple[RefuterVote, ...]

    @property
    def refute_count(self) -> int:
        return sum(1 for vote in self.votes if vote.refuted)

    @property
    def uphold_count(self) -> int:
        return len(self.votes) - self.refute_count

    @property
    def refuted(self) -> bool:
        # Majority rules; a tie upholds the claim, since the burden of proof
        # rests on the refuters rather than on the claim itself.
        return self.refute_count > self.uphold_count

    @property
    def verdict(self) -> str:
        return "refuted" if self.refuted else "upheld"


def run_debate(
    claim: str,
    *,
    rounds: int = 3,
    client: LLMClient | None = None,
) -> DebateResult:
    """Run a ``rounds``-round pro/con debate, then judge the transcript.

    Each round the pro speaks first, then the con — and because the con is asked
    after the pro's argument is appended, it always rebuts the just-made point.
    """
    if rounds < 1:
        raise ValueError("rounds must be at least 1")
    client = client or AnthropicClient()
    pro, con = Debater("pro", client), Debater("con", client)
    judge = Judge(client)

    transcript: list[Argument] = []
    round_objs: list[Round] = []
    for number in range(1, rounds + 1):
        pro_arg = pro.argue(claim, transcript, number)
        transcript.append(pro_arg)
        con_arg = con.argue(claim, transcript, number)
        transcript.append(con_arg)
        round_objs.append(Round(number=number, pro=pro_arg, con=con_arg))

    verdict = judge.score(claim, transcript)
    return DebateResult(claim=claim, rounds=tuple(round_objs), verdict=verdict)


def verify_claim(
    claim: str,
    *,
    panel_size: int = 3,
    client: LLMClient | None = None,
) -> VerificationResult:
    """Ask ``panel_size`` independent refuters to challenge ``claim`` and tally."""
    if panel_size < 1:
        raise ValueError("panel_size must be at least 1")
    client = client or AnthropicClient()
    votes = tuple(Refuter(client, index=i).refute(claim) for i in range(panel_size))
    return VerificationResult(claim=claim, votes=votes)
