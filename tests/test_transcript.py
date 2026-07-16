"""Tests for Markdown rendering of debates and verifications."""
import contextlib
import io
import os
import tempfile
import unittest

from debate.client import DEMO_DEBATE_CLAIM, DEMO_VERIFY_CLAIM, build_mock_client
from debate.engine import run_debate, verify_claim
from debate.transcript import (
    render_debate_markdown,
    render_verification_markdown,
    write_markdown,
)


class DebateMarkdownTests(unittest.TestCase):
    def setUp(self):
        self.result = run_debate(DEMO_DEBATE_CLAIM, client=build_mock_client())
        self.md = render_debate_markdown(self.result)

    def test_contains_scorecard_table(self):
        self.assertIn("## Scorecard", self.md)
        self.assertIn("| Side | Evidence | Logic | Rebuttal | Total |", self.md)
        self.assertIn("| Pro | 5 | 4 | 4 | 13 |", self.md)

    def test_contains_claim_rounds_and_winner(self):
        self.assertIn(f"# Debate: {DEMO_DEBATE_CLAIM}", self.md)
        self.assertIn("### Round 1", self.md)
        self.assertIn("### Round 3", self.md)
        self.assertIn("PRO wins", self.md)

    def test_contains_argument_text(self):
        self.assertIn(self.result.rounds[0].pro.text, self.md)
        self.assertIn(self.result.rounds[2].con.text, self.md)


class VerificationMarkdownTests(unittest.TestCase):
    def test_contains_verdict_and_panel(self):
        result = verify_claim(DEMO_VERIFY_CLAIM, client=build_mock_client())
        md = render_verification_markdown(result)
        self.assertIn("**Verdict: REFUTED** (2 refute / 1 uphold)", md)
        self.assertIn("## Panel", md)
        self.assertIn("| #3 | Uphold |", md)


class WriteMarkdownTests(unittest.TestCase):
    def test_writes_file_matching_stdout(self):
        md = render_verification_markdown(
            verify_claim(DEMO_VERIFY_CLAIM, client=build_mock_client())
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "out.md")
            with contextlib.redirect_stdout(io.StringIO()):
                write_markdown(md, path)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), md)


if __name__ == "__main__":
    unittest.main()
