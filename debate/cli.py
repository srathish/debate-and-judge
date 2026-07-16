"""Command-line interface: the ``debate`` and ``verify`` subcommands."""
from __future__ import annotations

import argparse
import sys

from .client import (
    DEMO_DEBATE_CLAIM,
    DEMO_VERIFY_CLAIM,
    AnthropicClient,
    LLMClient,
    LLMError,
    build_mock_client,
)
from .engine import run_debate, verify_claim
from .transcript import (
    render_debate_markdown,
    render_verification_markdown,
    write_markdown,
)


def _build_client(mock: bool) -> LLMClient:
    return build_mock_client() if mock else AnthropicClient()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="debate-and-judge",
        description="Adversarial verification for LLM outputs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    debate = sub.add_parser("debate", help="Run a multi-round pro/con debate and judge it.")
    debate.add_argument("claim", nargs="?", help="Proposition to debate.")
    debate.add_argument("--mock", action="store_true", help="Use the offline scripted demo.")
    debate.add_argument("--rounds", type=int, default=3, help="Number of rounds (default 3).")
    debate.add_argument("--out", help="Also write the transcript to this file.")

    verify = sub.add_parser("verify", help="Fact-check a claim with a refuter panel.")
    verify.add_argument("claim", nargs="?", help="Claim to verify.")
    verify.add_argument("--mock", action="store_true", help="Use the offline scripted demo.")
    verify.add_argument("--panel", type=int, default=3, help="Panel size (default 3).")
    verify.add_argument("--out", help="Also write the report to this file.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.claim is None:
        if not args.mock:
            parser.error("a claim is required (or pass --mock for the built-in demo)")
        args.claim = DEMO_DEBATE_CLAIM if args.command == "debate" else DEMO_VERIFY_CLAIM

    try:
        client = _build_client(args.mock)
        if args.command == "debate":
            markdown = render_debate_markdown(
                run_debate(args.claim, rounds=args.rounds, client=client)
            )
        else:
            markdown = render_verification_markdown(
                verify_claim(args.claim, panel_size=args.panel, client=client)
            )
    except LLMError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    write_markdown(markdown, args.out)
    return 0
