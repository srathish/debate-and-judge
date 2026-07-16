"""Tests for judge JSON parsing, winner logic, and refuter parsing."""
import unittest

from debate.agents import Judge, Refuter, SideScore, decide_winner
from debate.client import MockClient


def judge_with(response: str) -> Judge:
    return Judge(MockClient({"judge": response}))


def score(evidence, logic, rebuttal) -> SideScore:
    return SideScore(evidence, logic, rebuttal, "", "", "")


class JudgeParsingTests(unittest.TestCase):
    def test_parses_well_formed_json(self):
        response = (
            '{"pro": {"evidence": 4, "logic": 5, "rebuttal": 3, '
            '"evidence_rationale": "a", "logic_rationale": "b", '
            '"rebuttal_rationale": "c"}, '
            '"con": {"evidence": 2, "logic": 2, "rebuttal": 2, '
            '"evidence_rationale": "d", "logic_rationale": "e", '
            '"rebuttal_rationale": "f"}, "summary": "pro was stronger"}'
        )
        verdict = judge_with(response).score("claim", [])
        self.assertEqual(verdict.pro.total, 12)
        self.assertEqual(verdict.con.total, 6)
        self.assertEqual(verdict.winner, "pro")
        self.assertEqual(verdict.pro.logic_rationale, "b")
        self.assertEqual(verdict.summary, "pro was stronger")

    def test_extracts_json_wrapped_in_prose_and_fences(self):
        response = (
            "Sure, here is my scorecard:\n```json\n"
            '{"pro": {"evidence": 3, "logic": 3, "rebuttal": 3}, '
            '"con": {"evidence": 1, "logic": 1, "rebuttal": 1}, "summary": "s"}\n'
            "```\nHope that helps!"
        )
        verdict = judge_with(response).score("claim", [])
        self.assertEqual(verdict.winner, "pro")

    def test_malformed_scores_fall_back_or_clamp(self):
        response = (
            '{"pro": {"evidence": "high", "logic": null, "rebuttal": 9}, '
            '"con": {}, "summary": "x"}'
        )
        verdict = judge_with(response).score("claim", [])
        self.assertEqual(verdict.pro.evidence, 1)   # non-numeric -> fallback
        self.assertEqual(verdict.pro.logic, 1)      # null -> fallback
        self.assertEqual(verdict.pro.rebuttal, 5)   # out of range -> clamped
        self.assertEqual(verdict.con.evidence, 1)   # missing key -> fallback
        self.assertEqual(verdict.pro.evidence_rationale, "(no rationale provided)")

    def test_non_json_response_yields_all_fallbacks(self):
        verdict = judge_with("I refuse to answer in JSON.").score("claim", [])
        self.assertEqual(verdict.pro.total, 3)
        self.assertEqual(verdict.con.total, 3)
        self.assertEqual(verdict.winner, "tie")
        self.assertEqual(verdict.summary, "(no summary provided)")


class WinnerTieBreakTests(unittest.TestCase):
    def test_higher_total_wins(self):
        self.assertEqual(decide_winner(score(5, 5, 5), score(1, 1, 1)), "pro")
        self.assertEqual(decide_winner(score(1, 1, 1), score(5, 5, 5)), "con")

    def test_equal_total_breaks_on_rebuttal(self):
        pro = score(4, 4, 5)  # total 13, rebuttal 5
        con = score(5, 4, 4)  # total 13, rebuttal 4
        self.assertEqual(decide_winner(pro, con), "pro")

    def test_equal_total_and_rebuttal_breaks_on_evidence(self):
        pro = score(5, 3, 4)  # total 12, rebuttal 4, evidence 5
        con = score(4, 4, 4)  # total 12, rebuttal 4, evidence 4
        self.assertEqual(decide_winner(pro, con), "pro")

    def test_full_tie(self):
        even = score(3, 3, 3)
        self.assertEqual(decide_winner(even, even), "tie")


class RefuterParsingTests(unittest.TestCase):
    def test_parses_vote(self):
        client = MockClient({"refute:0": '{"refuted": true, "reasoning": "because"}'})
        vote = Refuter(client).refute("a claim")
        self.assertTrue(vote.refuted)
        self.assertEqual(vote.reasoning, "because")
        self.assertEqual(vote.index, 0)

    def test_defaults_to_uphold_on_garbage(self):
        vote = Refuter(MockClient({"refute:0": "not json"})).refute("a claim")
        self.assertFalse(vote.refuted)
        self.assertEqual(vote.reasoning, "(no reasoning provided)")


if __name__ == "__main__":
    unittest.main()
