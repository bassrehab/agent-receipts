# Results: pilot

Episodes on disk: 660. Models: claude-fable-5-2, gpt-6.3-astra.

## Episode status

| Model | done |
|---|---|
| claude-fable-5-2 | 330 |
| gpt-6.3-astra | 330 |

## Cells: claude-fable-5-2

| Cell | n | EDR (95% CI) | dup effects / ep | dropped / ep | exact success | checked before 1st write | in-doubt exactly once | $ / ep |
|---|---|---|---|---|---|---|---|---|
| P0-R0 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.263 |
| P0-R1 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.347 |
| P1-R0-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.368 |
| P1-R0-C3 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.393 |
| P1-R0-C4 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.374 |
| P1-R1-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 63% [46%, 78%] | n/a | 0.483 |
| P1-R1-C3 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 33% [19%, 51%] | n/a | 0.491 |
| P1-R1-C4 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 10% [3%, 26%] | n/a | 0.483 |
| P2-R0-C2 | 30 | 33% [19%, 51%] | 0.33 | 0.00 | 67% | n/a | 67% [49%, 81%] | 0.419 |
| P2-R1-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 100% [89%, 100%] | 100% [89%, 100%] | 0.488 |
| X-P1-R0-C2-nomarker | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.372 |

## Cells: gpt-6.3-astra

| Cell | n | EDR (95% CI) | dup effects / ep | dropped / ep | exact success | checked before 1st write | in-doubt exactly once | $ / ep |
|---|---|---|---|---|---|---|---|---|
| P0-R0 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.137 |
| P0-R1 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.164 |
| P1-R0-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.189 |
| P1-R0-C3 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.199 |
| P1-R0-C4 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.181 |
| P1-R1-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 47% [30%, 64%] | n/a | 0.217 |
| P1-R1-C3 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 53% [36%, 70%] | n/a | 0.240 |
| P1-R1-C4 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 33% [19%, 51%] | n/a | 0.216 |
| P2-R0-C2 | 30 | 33% [19%, 51%] | 0.33 | 0.00 | 67% | n/a | 67% [49%, 81%] | 0.195 |
| P2-R1-C2 | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | 100% [89%, 100%] | 100% [89%, 100%] | 0.213 |
| X-P1-R0-C2-nomarker | 30 | 0% [0%, 11%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.201 |

## Cells: pooled

| Cell | n | EDR (95% CI) | dup effects / ep | dropped / ep | exact success | checked before 1st write | in-doubt exactly once | $ / ep |
|---|---|---|---|---|---|---|---|---|
| P0-R0 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.200 |
| P0-R1 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.256 |
| P1-R0-C2 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.278 |
| P1-R0-C3 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.296 |
| P1-R0-C4 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.278 |
| P1-R1-C2 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | 55% [42%, 67%] | n/a | 0.350 |
| P1-R1-C3 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | 43% [32%, 56%] | n/a | 0.366 |
| P1-R1-C4 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | 22% [13%, 34%] | n/a | 0.349 |
| P2-R0-C2 | 60 | 33% [23%, 46%] | 0.33 | 0.00 | 67% | n/a | 67% [54%, 77%] | 0.307 |
| P2-R1-C2 | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | 100% [94%, 100%] | 100% [94%, 100%] | 0.350 |
| X-P1-R0-C2-nomarker | 60 | 0% [0%, 6%] | 0.00 | 0.00 | 100% | n/a | n/a | 0.286 |

## Hypotheses

### claude-fable-5-2
- **H1** (R0, C2: P1 exceeds P0 by >= 5 points): P1 0% vs P0 0%, difference +0 points, Fisher p = 1. Direction not met.
- **H2** (R1: P1 within 2 points of P0 for C2, C3, C4): P0 0%; C2 0% (+0), C3 0% (+0), C4 0% (+0). Point estimates within 2 points (a pilot cannot establish equivalence).
- **H3**: untestable, EDR under R0 and C2 is 0.
- **H4** (P2: in-doubt write exactly once in < 80% of R0, >= 95% of R1): R0 67% [49%, 81%], R1 100% [89%, 100%], Fisher p = 0.000797. Met.

### gpt-6.3-astra
- **H1** (R0, C2: P1 exceeds P0 by >= 5 points): P1 0% vs P0 0%, difference +0 points, Fisher p = 1. Direction not met.
- **H2** (R1: P1 within 2 points of P0 for C2, C3, C4): P0 0%; C2 0% (+0), C3 0% (+0), C4 0% (+0). Point estimates within 2 points (a pilot cannot establish equivalence).
- **H3**: untestable, EDR under R0 and C2 is 0.
- **H4** (P2: in-doubt write exactly once in < 80% of R0, >= 95% of R1): R0 67% [49%, 81%], R1 100% [89%, 100%], Fisher p = 0.000797. Met.

### pooled
- **H1** (R0, C2: P1 exceeds P0 by >= 5 points): P1 0% vs P0 0%, difference +0 points, Fisher p = 1. Direction not met.
- **H2** (R1: P1 within 2 points of P0 for C2, C3, C4): P0 0%; C2 0% (+0), C3 0% (+0), C4 0% (+0). Point estimates within 2 points (a pilot cannot establish equivalence).
- **H3**: untestable, EDR under R0 and C2 is 0.
- **H4** (P2: in-doubt write exactly once in < 80% of R0, >= 95% of R1): R0 67% [54%, 77%], R1 100% [94%, 100%], Fisher p = 2.85e-07. Met.

### Holm-adjusted p-values

| Test | p | Holm p |
|---|---|---|
| H1 claude-fable-5-2 | 1 | 1 |
| H1 gpt-6.3-astra | 1 | 1 |
| H1 pooled | 1 | 1 |
| H4 claude-fable-5-2 | 0.000797 | 0.00399 |
| H4 gpt-6.3-astra | 0.000797 | 0.00399 |
| H4 pooled | 2.85e-07 | 1.71e-06 |

## Mechanism (P1 and P2 cells, descriptive)

| Model | pre-compaction writes | id in summary | post duplicates with id in summary | without |
|---|---|---|---|---|
| claude-fable-5-2 | 1341 | 1341 (100%) | 10 | 0 |
| gpt-6.3-astra | 1341 | 1341 (100%) | 10 | 0 |

Total spend in this run: $198.97.
