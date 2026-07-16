"""End-to-end CLI tests using the offline mock, plus the missing-key path."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from debate.cli import main
from debate.client import AnthropicClient, LLMError


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue()


class CliMockTests(unittest.TestCase):
    def test_debate_mock_uses_demo_claim(self):
        code, output = run_cli(["debate", "--mock"])
        self.assertEqual(code, 0)
        self.assertIn("## Scorecard", output)
        self.assertIn("PRO wins", output)

    def test_debate_mock_with_explicit_claim(self):
        code, output = run_cli(["debate", "Some claim", "--mock", "--rounds", "3"])
        self.assertEqual(code, 0)
        self.assertIn("# Debate: Some claim", output)

    def test_verify_mock_runs(self):
        code, output = run_cli(["verify", "--mock"])
        self.assertEqual(code, 0)
        self.assertIn("REFUTED", output)

    def test_verify_mock_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "report.md")
            code, _ = run_cli(["verify", "--mock", "--out", path])
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(path))
            with open(path, encoding="utf-8") as handle:
                self.assertIn("## Panel", handle.read())


class CliErrorTests(unittest.TestCase):
    def test_missing_api_key_raises_friendly_error(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(LLMError) as ctx:
                AnthropicClient()
        self.assertIn("ANTHROPIC_API_KEY", str(ctx.exception))

    def test_live_mode_without_key_returns_error_code(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            code, _ = run_cli(["debate", "a real claim"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
