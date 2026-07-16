"""Tests for round alternation, transcript ordering, and panel vote logic."""
import unittest

from debate.agents import RefuterVote
from debate.client import DEMO_DEBATE_CLAIM, DEMO_VERIFY_CLAIM, build_mock_client
from debate.engine import VerificationResult, run_debate, verify_claim


class DebateFlowTests(unittest.TestCase):
    def test_round_alternation_and_call_order(self):
        client = build_mock_client()
        result = run_debate(DEMO_DEBATE_CLAIM, rounds=3, client=client)

        self.assertEqual(len(result.rounds), 3)
        self.assertEqual([r.number for r in result.rounds], [1, 2, 3])
        for rnd in result.rounds:
            self.assertEqual(rnd.pro.side, "pro")
            self.assertEqual(rnd.con.side, "con")

        # Pro speaks before con each round; the judge is called last.
        self.assertEqual(
            client.calls,
            [
                "debate:pro:1", "debate:con:1",
                "debate:pro:2", "debate:con:2",
                "debate:pro:3", "debate:con:3",
                "judge",
            ],
        )

    def test_flat_transcript_ordering(self):
        result = run_debate(DEMO_DEBATE_CLAIM, client=build_mock_client())
        self.assertEqual(
            [arg.side for arg in result.arguments],
            ["pro", "con", "pro", "con", "pro", "con"],
        )
        self.assertEqual([arg.round for arg in result.arguments], [1, 1, 2, 2, 3, 3])

    def test_end_to_end_mock_debate(self):
        result = run_debate(DEMO_DEBATE_CLAIM, client=build_mock_client())
        self.assertEqual(result.verdict.pro.total, 13)
        self.assertEqual(result.verdict.con.total, 12)
        self.assertEqual(result.verdict.winner, "pro")

    def test_rejects_zero_rounds(self):
        with self.assertRaises(ValueError):
            run_debate(DEMO_DEBATE_CLAIM, rounds=0, client=build_mock_client())


class VerificationTests(unittest.TestCase):
    def _result(self, flags) -> VerificationResult:
        votes = tuple(RefuterVote(i, flag, "") for i, flag in enumerate(flags))
        return VerificationResult(claim="c", votes=votes)

    def test_end_to_end_mock_verify(self):
        result = verify_claim(DEMO_VERIFY_CLAIM, client=build_mock_client())
        self.assertEqual(result.refute_count, 2)
        self.assertEqual(result.uphold_count, 1)
        self.assertTrue(result.refuted)
        self.assertEqual(result.verdict, "refuted")

    def test_majority_refute(self):
        self.assertTrue(self._result([True, True, False]).refuted)

    def test_majority_uphold(self):
        self.assertFalse(self._result([True, False, False]).refuted)

    def test_tie_upholds_the_claim(self):
        outcome = self._result([True, False])
        self.assertFalse(outcome.refuted)
        self.assertEqual(outcome.verdict, "upheld")


if __name__ == "__main__":
    unittest.main()
