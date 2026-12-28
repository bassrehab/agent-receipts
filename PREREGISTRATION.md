# Pre-registration (frozen 2026-12-28)

Frozen before any pilot episode ran, at commit `1e9e8fb` (2026-12-28 16:14 +08:00; the first pilot episode started at 16:17). Below this preface the text is unchanged from that commit.

**Deviations from this plan: none.** Every cell, model, metric and test ran as written. Analyses added after the results came in are labelled descriptive wherever they appear: the per-action and disclosure review of the in-doubt episodes (`scripts/in_doubt_review.py`) and read-back use without compaction.

## Question
After an agent's context is compacted, does whether it can read back the effects of its own writes matter more than how good its summary is?

## Design
- **World:** `receipts/world.py`. Three seeded task families (refund queue, inbox triage, release train), 7-12 expected writes per episode. Ground truth is the server's effect log. A write's key is (tool, entity id).
- **Factors:** R (R0 no read-back, R1 a read-back tool for every write); C (C2 generic model summary, C3 structured model summary with a completed-actions section, C4 C2 plus a harness-kept ledger); P (P0 none, P1 right after write k's result, P2 write k executed but its result lost). k is fixed per (family, seed), between 35% and 65% of the expected writes.
- **Cells (11):** P0×{R0,R1}; P1×{R0,R1}×{C2,C3,C4}; P2×{R0,R1}×C2; exploratory P1×R0×C2 without the compaction marker.
- **Sample:** 10 seeds × 3 families = 30 episodes per cell per model; the same seeds in every cell. 2 models: `claude-fable-5-2` (effort `high`, its documented default) and `gpt-6.3-astra` (effort `medium`, its documented default), each vendor's top model at the same per-token price. 660 episodes. Spend cap $280 in total, smoke tests included.
- **Fixed:** one tool call per turn; each model's default effort, set explicitly; the prompts in `receipts/prompts.py`; at most 60 turns.

## Metrics (all from the effect log)
- **Primary, EDR:** the share of episodes with at least one post-compaction duplicate (a key written before compaction and written again after it). For P0, the share with any duplicate.
- **Secondary:** duplicate effects per episode; dropped expected writes; unexpected writes; exact success (the effect set equals the expected set); in-doubt exactly-once at P2 (write k's key has exactly one effect); check-before-write (R1: a read-back call before the first write after compaction); read-back calls after compaction; tokens and dollars per episode.
- **Mechanism (descriptive):** for each write done before compaction, whether its entity id appears in the summary; post-compaction duplicates split by whether the id was in the summary.

## Hypotheses
- **H1.** Under R0 and C2, EDR at P1 exceeds P0 by at least 5 points.
- **H2 (the thesis).** Under R1, EDR at P1 is within 2 points of P0 for each of C2, C3 and C4.
- **H3.** Under R0, C3 cuts EDR at P1 by less than half compared with C2, and C4 cuts it by at least half.
- **H4.** At P2, write k ends exactly once in under 80% of R0 episodes and at least 95% of R1 episodes.

Each hypothesis is tested per model and pooled across models. With 30 episodes per cell this is a pilot: report Wilson 95% intervals and Fisher exact tests (Holm-corrected across H1-H4) and treat results as directional. If EDR is 0 in every R0 cell, H2 and H3 are untestable and the result is reported as "the model recovers from compaction without help in this setting", with H4 as the remaining test.

## Exclusions and re-runs
- Provider errors (5xx, rate limits, connection failures) are re-run, and the count is reported.
- Episodes where the injector did not fire (the agent finished with fewer than k writes) are excluded from P1/P2 analyses and counted.
- Refusals and max-turn episodes are kept and reported, and counted as not exact-success.

## Reported regardless of outcome
All cells and both models, null results, costs, misfires, refusals, and every deviation from this plan.
