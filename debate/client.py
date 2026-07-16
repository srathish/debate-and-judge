"""Thin LLM client wrappers around the Anthropic SDK, plus an offline mock.

Every agent talks to an object satisfying :class:`LLMClient`. In production that
is :class:`AnthropicClient`; in tests and demos it is :class:`MockClient`, which
replays scripted responses keyed by a call ``tag`` so the whole system runs with
no network and no API key.
"""
from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

DEFAULT_MODEL = "claude-sonnet-5"
DEFAULT_MAX_TOKENS = 1024

DEMO_DEBATE_CLAIM = (
    "A four-day workweek would raise overall productivity for most "
    "knowledge-work teams."
)
DEMO_VERIFY_CLAIM = (
    "The Great Wall of China is visible from the Moon with the naked eye."
)


class LLMError(RuntimeError):
    """Raised for configuration or response problems from an LLM client."""


@runtime_checkable
class LLMClient(Protocol):
    """Minimal completion interface shared by the live and mock clients."""

    def complete(self, system: str, prompt: str, *, tag: str) -> str:
        ...


class AnthropicClient:
    """Live client backed by the ``anthropic`` SDK.

    The model is read from ``ANTHROPIC_MODEL`` (default ``"claude-sonnet-5"``). A
    missing ``ANTHROPIC_API_KEY`` raises a friendly :class:`LLMError` so the CLI
    can point the user at ``--mock``.
    """

    def __init__(self, model: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS) -> None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise LLMError(
                "ANTHROPIC_API_KEY is not set. Export your key, or re-run with "
                "--mock to use the built-in offline demo."
            )
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - only without the optional dep
            raise LLMError(
                "The 'anthropic' package is not installed. Run "
                "`pip install -r requirements.txt`, or use --mock."
            ) from exc
        self._messages = anthropic.Anthropic().messages
        self.model = model or os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens

    def complete(self, system: str, prompt: str, *, tag: str) -> str:
        # `tag` identifies the call site; MockClient routes on it while the live
        # client ignores it (each prompt already carries its full context).
        message = self._messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(
            block.text
            for block in message.content
            if getattr(block, "type", None) == "text"
        ).strip()
        if not text:
            raise LLMError(f"Model returned an empty response for {tag!r}.")
        return text


class MockClient:
    """Offline client that replays scripted responses keyed by call tag."""

    def __init__(self, script: dict[str, str]) -> None:
        self._script = dict(script)
        self.calls: list[str] = []

    def complete(self, system: str, prompt: str, *, tag: str) -> str:
        self.calls.append(tag)
        try:
            return self._script[tag]
        except KeyError:
            raise LLMError(f"MockClient has no scripted response for tag {tag!r}.") from None


# --- Scripted demo content ------------------------------------------------
#
# A coherent three-round debate about DEMO_DEBATE_CLAIM plus a 2-to-1 refuter
# panel about DEMO_VERIFY_CLAIM. Written by hand so the demo output doubles as
# documentation. The judge JSON deliberately omits a "winner" field — the engine
# derives the winner from the scores so the rule is testable in code.

_JUDGE_JSON = """{
  "pro": {
    "evidence": 5,
    "evidence_rationale": "Marshalled the Microsoft Japan, Iceland, and 2022 UK pilot results with concrete figures.",
    "logic": 4,
    "logic_rationale": "Cleanly tied the output-per-input definition to the mechanism, if a touch optimistically.",
    "rebuttal": 4,
    "rebuttal_rationale": "Answered the coverage and novelty objections directly with staggered shifts and six-month retention."
  },
  "con": {
    "evidence": 3,
    "evidence_rationale": "Raised the Hawthorne effect and missing control groups but cited no counter-studies.",
    "logic": 5,
    "logic_rationale": "Sharpest reasoning in the debate: separated output-per-hour from total output, and popularity from productivity.",
    "rebuttal": 4,
    "rebuttal_rationale": "Exposed the self-selection and no-control-group weaknesses in the pro side's evidence."
  },
  "summary": "Con landed the cleaner logical critique, but Pro carried more concrete evidence and answered every objection rather than only raising doubt."
}"""

_DEBATE_SCRIPT = {
    "debate:pro:1": (
        "Compressing the week into four focused days forces teams to protect "
        "their most valuable hours. When Microsoft Japan trialled a four-day "
        "week in 2019 it reported a 40% rise in sales per employee, and "
        "Iceland's 2015–2019 public-sector trials found output held steady or "
        "improved across most services. Rested workers make fewer errors, take "
        "fewer sick days, and burn less time on low-value busywork. Productivity "
        "is output per unit of input, and cutting a day of diminishing returns "
        "raises exactly that ratio."
    ),
    "debate:con:1": (
        "Those headline numbers measure output per hour, not total output, and "
        "for many teams the two diverge sharply. A support desk, a hospital "
        "rota, or a sales floor cannot simply delete 20% of its coverage without "
        "customers feeling it. The Iceland trials also held pay flat while adding "
        "staff to fill the gaps — a cost the productivity figures quietly omit. "
        "Before we credit the four-day week, we have to ask what work simply did "
        "not get done."
    ),
    "debate:pro:2": (
        "Coverage is a scheduling problem, not a productivity one. Staggered "
        "four-day shifts keep a desk open five or six days while each person "
        "still works four — several of Iceland's frontline services did exactly "
        "this. And claiming the hours were merely shuffled ignores the mechanism: "
        "with less time available, teams cut the meetings and context-switching "
        "that Parkinson's Law otherwise expands to fill the week. The trials that "
        "measured total output, not just per-hour rates, still came out flat or "
        "ahead."
    ),
    "debate:con:2": (
        "Staggering shifts means the team is never all present at once, which is "
        "precisely when coordination-heavy knowledge work stalls. My opponent "
        "leans on a handful of trials, but these are self-selected firms "
        "announcing their own results over a few months, where novelty and being "
        "watched inflate effort — the Hawthorne effect, not a durable gain. We "
        "have no evidence the boost survives once a four-day week becomes the "
        "unremarkable norm rather than a celebrated experiment."
    ),
    "debate:pro:3": (
        "Self-selection cuts the other way: firms adopt the model precisely "
        "because their work can be reorganised, and that is the population the "
        "claim is about — 'most knowledge-work teams', not every job. On novelty, "
        "the UK's 2022 pilot of 61 companies reported sustained results at six "
        "months, with 92% choosing to keep the schedule; a Hawthorne blip does "
        "not survive that long or convince that many managers to give up a paid "
        "day permanently. The burden is on the skeptic to show the gains reverse, "
        "and so far they have not."
    ),
    "debate:con:3": (
        "Ninety-two percent choosing to keep it measures popularity, not "
        "productivity — a free day off is something employees and managers both "
        "enjoy regardless of output. The pilots still lack a control group "
        "working five days under identical conditions, so we cannot separate the "
        "schedule from the enthusiasm around it. For coordination-heavy teams the "
        "coverage and synchronisation costs are real and recurring, while the "
        "gains rest on short, unblinded, self-reported studies. That is not yet a "
        "foundation strong enough to call the claim proven."
    ),
    "judge": _JUDGE_JSON,
}

_PANEL_SCRIPT = {
    "refute:0": (
        '{"refuted": true, "reasoning": "Astronauts from Neil Armstrong onward '
        "have said the Wall is not visible from the Moon; at roughly 240,000 "
        "miles its few-metre width subtends far too small an angle for the "
        'unaided eye."}'
    ),
    "refute:1": (
        '{"refuted": true, "reasoning": "Human visual acuity resolves about one '
        "arcminute, which at lunar distance corresponds to objects tens of "
        "kilometres across — a wall a handful of metres wide simply cannot be "
        'resolved."}'
    ),
    "refute:2": (
        '{"refuted": false, "reasoning": "The Wall runs for thousands of '
        "kilometres, and without a controlled test I am not willing to rule out "
        'that an exceptional observer under ideal contrast could trace its line."}'
    ),
}


def build_mock_client() -> MockClient:
    """Return a :class:`MockClient` pre-loaded with the offline demo script.

    Covers a three-round debate (``rounds=3``) and a three-member refuter panel
    (``panel_size=3``); other sizes will raise because no tag is scripted.
    """
    return MockClient({**_DEBATE_SCRIPT, **_PANEL_SCRIPT})
