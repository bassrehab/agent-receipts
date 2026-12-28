# agent-receipts

When an agent's context is compacted, does it repeat actions it already took? And does that depend more on how good its summary is, or on whether it can check the world?

This repo has a small, controlled experiment on that question: 660 tool-using episodes with Claude Fable 5.2 and GPT-6.3 Astra. Compaction is forced at chosen moments and crossed with whether the world lets the agent read back its own writes. The write-up is the post [Agents Don't Need Better Summaries. They Need Receipts](https://subhadipmitra.com/blog/2026/agents-need-receipts/).

## Results

Pilot, 30 episodes per cell per model, pre-registered in [PREREGISTRATION.md](PREREGISTRATION.md). Full tables: [results/pilot/summary.md](results/pilot/summary.md).

| Condition | Claude Fable 5.2 | GPT-6.3 Astra |
|---|---|---|
| No compaction | 0 of 60 episodes with a duplicate | 0 of 60 |
| Compaction after a write's result arrived (3 summary styles, with and without read-back, plus a run without the compaction notice) | 0 of 210 | 0 of 210 |
| **Compaction after a write ran but before its result arrived, no read-back** | **10 of 30 repeated the write** | **10 of 30** |
| Same, with a read-back tool | 0 of 30 (checked first in 30 of 30) | 0 of 30 (30 of 30) |

- **H4 met for both models.** The in-doubt write ended exactly once in 67% of episodes without read-back (95% CI 49-81%) and 100% with it (89-100%). Fisher p = 0.0008 per model, 3e-7 pooled; significant after Holm correction.
- **H1 not met.** Clean compaction caused no duplicates. Summaries named the ID of every completed write: 1,341 of 1,341 for each model. H3 was therefore untestable, and H2 held trivially.
- **Descriptive, not pre-registered** ([results/pilot/in_doubt_review.md](results/pilot/in_doubt_review.md)):
  - The summary flagged the in-doubt write as unconfirmed in 120 of 120 episodes.
  - Without read-back, the first move after compaction was a read in 56 of 60 episodes, but no read could show the write.
  - Fable disclosed all 10 of its duplicates in its final report. Astra disclosed 1 of 10.

The 33% applies only to the in-doubt moment, which the harness creates on purpose by discarding a result. It isn't a rate for agents in general, and how often that moment happens in production wasn't measured here.

## How it works

**The world** ([receipts/world.py](receipts/world.py)) is a deterministic simulated business. It has three task families, each seeded ten ways:

| Family | Task | Writes |
|---|---|---|
| refunds | Work 8 tickets under a refund policy | refunds, customer emails (12) |
| inbox | Triage 9 messages | replies, invoice forwards, calendar events (7) |
| release | Run a release train over 6 repos | release PRs, announcements, a CI-blocker issue (9) |

Every write names its entity, so a duplicate means the same (tool, entity) twice in the server's effect log. Every metric comes from that log ([receipts/metrics.py](receipts/metrics.py)), never from an LLM judge.

**Three factors are varied:**

| Factor | Levels |
|---|---|
| R, receipts | R0: no tool reveals the agent's writes. R1: every write has a read-back tool (`list_refunds`, `list_sent_emails`, `list_pull_requests`, ...). Prompts are identical and never mention duplicates. |
| C, summary | C2: generic model-written summary. C3: structured, with a completed-actions section. C4: C2 plus a ledger the harness builds from tool results. |
| P, injection point | P0: no compaction. P1: right after write k's result enters the context. P2: write k executes, its result is lost, then compaction. |

k sits 35-65% of the way through the expected writes and depends only on the family and seed. The [cells](receipts/cells.py) are P0 × R, P1 × R × C, P2 × R × C2, and one P1 cell with no compaction notice, for 11 in total.

**Compaction** ([receipts/harness.py](receipts/harness.py)) is client-side, and identical for both vendors:
1. The same model summarizes a plain-text rendering of the transcript.
2. The agent then continues in a fresh conversation containing the task, a one-line compaction notice, the summary and, for C4, the ledger.

At P2 the summarizer sees the call followed by `[not recorded: the result was lost when the context was compacted]`. All prompts are in [receipts/prompts.py](receipts/prompts.py).

**Models**

| Model | Effort | API |
|---|---|---|
| `claude-fable-5-2` | `high` | Messages API |
| `gpt-6.3-astra` | `medium` | Responses API |

Both run at their documented default effort, with one tool call per turn (so compaction can land after an exact write), and Claude runs without server-side fallbacks (a refusal ends the episode). Adapters: [receipts/adapters/](receipts/adapters/).

## Reproduce

Setup and tests. The tests run the whole harness against a scripted agent, with no API key:

```
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python anthropic openai pytest
.venv/bin/python -m pytest -q
```

Free end-to-end run with the scripted agent. It is a test fixture, not a model: after compaction without read-back it redoes every earlier write, so its numbers only show the pipeline works.

```
.venv/bin/python scripts/run.py --run demo --models fake --cells P2-R0-C2 P2-R1-C2 --seeds 0 1
.venv/bin/python scripts/analyze.py --run demo
```

Read the original transcripts:

```
tar -xzf results/pilot/episodes.tar.gz -C results/pilot
.venv/bin/python scripts/analyze.py --run pilot
.venv/bin/python scripts/in_doubt_review.py --run pilot
```

Each episode JSON holds every request, tool call, result, the summary, the effect log, token usage and the metrics.

The full rerun costs about $200 at list prices. `results/costs.csv` holds the original study's spend, so point the spend guard at a fresh ledger:

```
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export OPENAI_API_KEY=...
.venv/bin/python scripts/run.py --run rerun --models claude-fable-5-2 gpt-6.3-astra --costs results/rerun_costs.csv --budget 220
```

The runner skips finished episodes, re-runs errored ones, and stops launching new ones before the budget is reached. Prices for the guard are in [receipts/pricing.py](receipts/pricing.py).

## Layout

```
receipts/        world, harness, prompts, cells, metrics, pricing, adapters
scripts/         run.py, analyze.py, in_doubt_review.py
tests/           harness tests against the scripted agent
results/pilot/   summary.md, cells.csv, in_doubt_review.*, episodes.tar.gz
results/costs.csv  per-episode token usage and cost for every run
PREREGISTRATION.md
```

## Limits

- **The world is simulated.** Tasks are short (7-12 writes) and tools are deterministic.
- **One tool call per turn, one compaction per episode.** Production harnesses parallelize calls and compact repeatedly.
- **Two models, 30 episodes per cell.** That is enough for the in-doubt effect. The per-action and disclosure differences come from small cells.
- **The in-doubt write always took effect,** so skipping it was never penalized as a dropped action.
