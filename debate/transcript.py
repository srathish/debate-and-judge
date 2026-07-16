"""Render debate and verification results as readable Markdown."""
from __future__ import annotations

from .agents import SideScore
from .engine import DebateResult, VerificationResult


def render_debate_markdown(result: DebateResult) -> str:
    """Render a full debate: rounds, scorecard table, and verdict."""
    lines = [f"# Debate: {result.claim}", "", "## Rounds", ""]
    for rnd in result.rounds:
        lines += [
            f"### Round {rnd.number}",
            "",
            f"**PRO.** {rnd.pro.text}",
            "",
            f"**CON.** {rnd.con.text}",
            "",
        ]

    lines += _scorecard_lines(result.verdict.pro, result.verdict.con)

    winner = result.verdict.winner
    banner = "Tie" if winner == "tie" else f"{winner.upper()} wins"
    lines += [
        "## Verdict",
        "",
        f"**{banner}** — Pro {result.verdict.pro.total} / Con {result.verdict.con.total}",
        "",
        result.verdict.summary,
    ]
    return "\n".join(lines).rstrip() + "\n"


def _scorecard_lines(pro: SideScore, con: SideScore) -> list[str]:
    lines = [
        "## Scorecard",
        "",
        "| Side | Evidence | Logic | Rebuttal | Total |",
        "| --- | --- | --- | --- | --- |",
        f"| Pro | {pro.evidence} | {pro.logic} | {pro.rebuttal} | {pro.total} |",
        f"| Con | {con.evidence} | {con.logic} | {con.rebuttal} | {con.total} |",
        "",
        "**Rationales**",
        "",
    ]
    for label, side in (("Pro", pro), ("Con", con)):
        lines += [
            f"- {label} · Evidence — {side.evidence_rationale}",
            f"- {label} · Logic — {side.logic_rationale}",
            f"- {label} · Rebuttal — {side.rebuttal_rationale}",
        ]
    lines.append("")
    return lines


def render_verification_markdown(result: VerificationResult) -> str:
    """Render a refuter-panel verdict and the per-refuter votes."""
    lines = [
        f"# Claim verification: {result.claim}",
        "",
        f"**Verdict: {result.verdict.upper()}** "
        f"({result.refute_count} refute / {result.uphold_count} uphold)",
        "",
        "## Panel",
        "",
        "| Refuter | Vote | Reasoning |",
        "| --- | --- | --- |",
    ]
    for vote in result.votes:
        decision = "Refute" if vote.refuted else "Uphold"
        lines.append(f"| #{vote.index + 1} | {decision} | {_cell(vote.reasoning)} |")
    return "\n".join(lines).rstrip() + "\n"


def _cell(text: str) -> str:
    """Make text safe inside a Markdown table cell."""
    return text.replace("|", "\\|").replace("\n", " ")


def write_markdown(markdown: str, path: str | None = None) -> None:
    """Print the Markdown to stdout and, if ``path`` is given, also write a file."""
    print(markdown)
    if path:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(markdown)
