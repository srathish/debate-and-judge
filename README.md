# debate-and-judge

Adversarial verification for LLM outputs. Instead of trusting a single model's
answer, I have two debaters argue opposing sides of a claim across several
rounds, then a rubric-driven judge scores the transcript and picks a winner.
There's also a lighter **refuter-panel** mode that fact-checks a single claim by
majority vote.

I built this to explore a simple idea: a claim that survives a determined
opponent is more trustworthy than one produced in a vacuum. The whole thing runs
offline with `--mock`, so you can see exactly what it does before wiring in an
API key.

## Overview

Two entry points, both available from the CLI:

- **`debate "<claim>"`** — a Pro and a Con debater alternate for N rounds. Each
  round a debater sees the full transcript so far and must rebut the opponent's
  most recent argument. A judge then scores each side on a fixed rubric
  (evidence / logic / rebuttal, 1–5 each, with a one-line rationale per
  dimension) and the winner is derived from the scores.
- **`verify "<claim>"`** — a panel of independent refuters each try to knock the
  claim down and return a structured `{refuted, reasoning}` vote. Majority rules.

Everything the model returns is parsed defensively: malformed JSON, missing
keys, and out-of-range scores fall back to safe defaults rather than crashing a
run.

## Architecture

```mermaid
flowchart TD
    CLI["cli.py<br/>debate / verify"] --> ENGINE["engine.py"]
    CLI --> CLIENT{"LLM client"}
    CLIENT -->|"--mock"| MOCK["MockClient<br/>scripted replies"]
    CLIENT -->|"live"| ANTH["AnthropicClient<br/>anthropic SDK"]

    ENGINE -->|run_debate| DEB["Debater(pro) / Debater(con)<br/>N rounds, alternating"]
    DEB --> JUDGE["Judge<br/>rubric JSON -> Verdict"]
    ENGINE -->|verify_claim| PANEL["Refuter x panel_size<br/>majority vote"]

    JUDGE --> TR["transcript.py<br/>Markdown"]
    PANEL --> TR
    TR --> OUT["stdout + optional file"]

    DEB -.calls.-> CLIENT
    JUDGE -.calls.-> CLIENT
    PANEL -.calls.-> CLIENT
```

Module map:

| File | Responsibility |
| --- | --- |
| `debate/client.py` | `LLMClient` protocol, live `AnthropicClient`, offline `MockClient`, and the scripted demo. |
| `debate/agents.py` | `Debater`, `Judge`, `Refuter` and their data types; all defensive parsing lives here. |
| `debate/engine.py` | `run_debate` and `verify_claim` — the orchestration and vote-tally logic. |
| `debate/transcript.py` | Markdown rendering (rounds, scorecard table, verdict) to stdout and a file. |
| `debate/cli.py` / `__main__.py` | Argument parsing and the `python -m debate` entry point. |

## Design decisions

- **One tiny client interface.** Every agent depends only on
  `complete(system, prompt, *, tag) -> str`. `AnthropicClient` wraps the
  `anthropic` SDK; `MockClient` replays scripted responses keyed by `tag`. Because
  the seam is a single method, the entire pipeline is testable with zero network
  and zero keys — the mock *is* the test double.
- **The winner is computed, not asked for.** The judge returns only rubric scores
  and a summary; `decide_winner` derives the outcome from totals. That keeps the
  result deterministic and unit-testable, and stops a chatty model from
  overriding its own numbers. Tie-break rule: **higher total wins; ties break on
  rebuttal, then evidence, otherwise a draw.**
- **Refuter-panel tie rule.** A claim is refuted only on a strict majority. On a
  tie (even panels) the claim is **upheld** — the burden of proof rests on the
  refuters, not on the claim.
- **Parse defensively, never trust the wire.** JSON is extracted from anywhere in
  the response (prose or code fences tolerated); scores are coerced to `int` and
  clamped to `[1, 5]`; anything unparseable falls back to the minimum score, and
  an unreadable refuter vote defaults to *uphold*. A bad model response degrades
  gracefully instead of raising.
- **Model config via env.** The model comes from `ANTHROPIC_MODEL`
  (default `claude-sonnet-5`); a missing `ANTHROPIC_API_KEY` raises a friendly
  error that points you at `--mock`.

## Quickstart

Python 3.11+. No install is needed for the mock demos or the tests.

### Without an API key (offline demo)

```bash
python -m debate debate --mock
python -m debate verify --mock
python -m debate debate --mock --out transcript.md   # also write a file
```

`--mock` replays a built-in three-round debate and a three-member refuter panel,
so it ignores the panel/round sizes and any claim you pass for the argument text.

### With an API key (live)

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
export ANTHROPIC_MODEL=claude-sonnet-5        # optional; this is the default

python -m debate debate "Nuclear power is essential for decarbonizing the grid." --rounds 3
python -m debate verify "Goldfish have a three-second memory." --panel 5 --out report.md
```

### Example output (`python -m debate debate --mock`, abridged)

```markdown
# Debate: A four-day workweek would raise overall productivity for most knowledge-work teams.

### Round 1
**PRO.** ... When Microsoft Japan trialled a four-day week in 2019 it reported a
40% rise in sales per employee ... Productivity is output per unit of input, and
cutting a day of diminishing returns raises exactly that ratio.

**CON.** Those headline numbers measure output per hour, not total output ... A
support desk, a hospital rota, or a sales floor cannot simply delete 20% of its
coverage without customers feeling it.

... (rounds 2–3 rebut each prior turn) ...

## Scorecard

| Side | Evidence | Logic | Rebuttal | Total |
| --- | --- | --- | --- | --- |
| Pro | 5 | 4 | 4 | 13 |
| Con | 3 | 5 | 4 | 12 |

## Verdict

**PRO wins** — Pro 13 / Con 12

Con landed the cleaner logical critique, but Pro carried more concrete evidence
and answered every objection rather than only raising doubt.
```

And `python -m debate verify --mock`:

```markdown
# Claim verification: The Great Wall of China is visible from the Moon with the naked eye.

**Verdict: REFUTED** (2 refute / 1 uphold)

| Refuter | Vote | Reasoning |
| --- | --- | --- |
| #1 | Refute | ... at ~240,000 miles its few-metre width subtends far too small an angle ... |
| #2 | Refute | Human visual acuity resolves about one arcminute ... a wall a few metres wide cannot be resolved. |
| #3 | Uphold | ... without a controlled test I am not willing to rule out an exceptional observer ... |
```

## How I know it works

The suite uses only the standard library (`unittest` + mocks) — no pip install
is required to run it:

```bash
python -m unittest discover -s tests -v
python -m py_compile $(find . -name '*.py' -not -path './.git/*')
```

29 tests cover the behaviour I care about:

- **Round alternation and transcript ordering** — the debater call order is
  exactly `pro, con` per round with the judge last, and the flat transcript reads
  `pro, con, pro, con, ...` (`test_engine.py`).
- **Judge JSON parsing** — well-formed JSON, JSON buried in prose/code fences,
  and a malformed-score fallback (non-numeric → minimum, out-of-range → clamped,
  garbage response → all defaults) (`test_agents.py`).
- **Majority vote and the tie rule** — 2-of-3 refute, 2-of-3 uphold, and an
  even-panel tie that upholds the claim (`test_engine.py`).
- **Markdown rendering** — the transcript contains the scorecard table, the
  rounds, the winner banner, and each argument's text; file output matches stdout
  (`test_transcript.py`).
- **End-to-end mock debate and mock verify** through the CLI, plus the
  friendly-error path when `ANTHROPIC_API_KEY` is missing (`test_cli.py`).

Because the mock client records every call, the tests assert on real behaviour
(who was asked what, in what order), not just return values.

## Limitations

- **The judge is an LLM, not an oracle.** A rubric makes scoring more consistent,
  but it does not make it correct — the judge can be swayed by a confident,
  well-structured argument that happens to be wrong. Adversarial verification
  raises the bar; it doesn't guarantee truth.
- **No retrieval.** Debaters and refuters reason from the model's own knowledge.
  There is no web search or citation checking, so a fabricated-but-plausible
  statistic can slip through. Grounding the agents in a search tool is the
  natural next step.
- **The mock is a fixed script.** `--mock` always replays the same debate and the
  same panel regardless of the claim, panel size, or round count you pass. It's a
  deterministic demo and test fixture, not a general offline mode.
- **Independent, not deliberating, refuters.** Panel members vote in isolation;
  they don't see each other's reasoning, so the panel can't converge or surface a
  disagreement it might resolve through discussion.
- **Cost and latency scale with rounds and panel size.** Each round is two model
  calls plus one for the judge; each refuter is another call. Live runs are
  sequential and untuned for throughput.
