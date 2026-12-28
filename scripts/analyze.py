"""Summarize a run: per-cell metrics with Wilson intervals, and H1-H4 as pre-registered.

  python scripts/analyze.py --run pilot

Writes results/<run>/summary.md and results/<run>/cells.csv.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from receipts.cells import CELLS  # noqa: E402
from receipts.metrics import episode_metrics, wilson  # noqa: E402
from receipts.pricing import cost  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """Fisher exact test on [[a, b], [c, d]]."""
    n1, n2, k = a + b, c + d, a + c
    def p(x):
        return math.comb(n1, x) * math.comb(n2, k - x) / math.comb(n1 + n2, k)
    p0 = p(a)
    lo, hi = max(0, k - n2), min(k, n1)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 * (1 + 1e-9)))


def holm(ps: dict[str, float]) -> dict[str, float]:
    items = sorted(ps.items(), key=lambda kv: kv[1])
    out, running = {}, 0.0
    for i, (name, p) in enumerate(items):
        running = max(running, min(1.0, p * (len(items) - i)))
        out[name] = running
    return out


def load(run: str) -> list[dict]:
    eps = []
    for p in sorted((ROOT / "results" / run / "episodes").glob("*/*/*.json")):
        ep = json.loads(p.read_text())
        ep["metrics"] = episode_metrics(ep)  # recompute from the effect log
        ep["usd"] = cost(ep["model"], {k: ep["usage_agent"][k] + ep["usage_summary"][k] for k in ep["usage_agent"]})
        eps.append(ep)
    return eps


def pct(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{max(0.0, 100 * x):.0f}%"


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"{pct(k / n) if n else 'n/a'} [{pct(lo)}, {pct(hi)}]"


def edr_flag(ep):
    """Primary outcome: post-compaction duplicate for P1/P2 cells, any duplicate for P0."""
    m = ep["metrics"]
    return m["episode_dup"] if ep["cell"].startswith("P0") else m["episode_post_dup"]


def usable(ep):
    if ep["status"] in ("error", "misfire"):
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    eps = load(args.run)
    out_dir = ROOT / "results" / args.run
    models = sorted({e["model"] for e in eps})
    groups = defaultdict(list)
    for e in eps:
        groups[(e["model"], e["cell"])].append(e)
        groups[("pooled", e["cell"])].append(e)

    lines = [f"# Results: {args.run}", "", f"Episodes on disk: {len(eps)}. Models: {', '.join(models)}.", ""]
    status = defaultdict(lambda: defaultdict(int))
    for e in eps:
        status[e["model"]][e["status"]] += 1
    lines += ["## Episode status", "", "| Model | " + " | ".join(sorted({s for d in status.values() for s in d})) + " |",
              "|---|" + "---|" * len({s for d in status.values() for s in d})]
    sts = sorted({s for d in status.values() for s in d})
    for m in models:
        lines.append(f"| {m} | " + " | ".join(str(status[m][s]) for s in sts) + " |")
    lines.append("")

    rows = []
    for model in models + ["pooled"]:
        lines += [f"## Cells: {model}", "",
                  "| Cell | n | EDR (95% CI) | dup effects / ep | dropped / ep | exact success | checked before 1st write | in-doubt exactly once | $ / ep |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for c in CELLS:
            g = [e for e in groups.get((model, c.name), []) if usable(e)]
            n = len(g)
            if not n:
                continue
            k = sum(edr_flag(e) for e in g)
            chk = [e["metrics"]["checked_before_first_write"] for e in g if "checked_before_first_write" in e["metrics"]]
            ido = [e["metrics"]["in_doubt_exactly_once"] for e in g if "in_doubt_exactly_once" in e["metrics"]]
            row = {
                "model": model, "cell": c.name, "n": n, "edr_k": k, "edr": k / n,
                "dup_effects_mean": sum(e["metrics"]["dup_effects"] for e in g) / n,
                "dropped_mean": sum(e["metrics"]["dropped"] for e in g) / n,
                "exact_success": sum(e["metrics"]["exact_success"] for e in g) / n,
                "checked_k": sum(chk), "checked_n": len(chk),
                "in_doubt_k": sum(ido), "in_doubt_n": len(ido),
                "usd_mean": sum(e["usd"] for e in g) / n,
            }
            rows.append(row)
            lines.append(
                f"| {c.name} | {n} | {ci(k, n)} | {row['dup_effects_mean']:.2f} | {row['dropped_mean']:.2f} | "
                f"{pct(row['exact_success'])} | {ci(sum(chk), len(chk)) if chk and c.R else 'n/a'} | "
                f"{ci(sum(ido), len(ido)) if ido else 'n/a'} | {row['usd_mean']:.3f} |")
        lines.append("")

    # Hypotheses (pre-registered), per model and pooled.
    R = {(r["model"], r["cell"]): r for r in rows}
    lines += ["## Hypotheses", ""]
    pvals = {}
    for model in models + ["pooled"]:
        get = lambda cell: R.get((model, cell))  # noqa: E731
        lines.append(f"### {model}")
        p0r0, p1c2, p1c3, p1c4 = get("P0-R0"), get("P1-R0-C2"), get("P1-R0-C3"), get("P1-R0-C4")
        if p0r0 and p1c2:
            diff = p1c2["edr"] - p0r0["edr"]
            p = fisher_two_sided(p1c2["edr_k"], p1c2["n"] - p1c2["edr_k"], p0r0["edr_k"], p0r0["n"] - p0r0["edr_k"])
            pvals[f"H1 {model}"] = p
            lines.append(f"- **H1** (R0, C2: P1 exceeds P0 by >= 5 points): P1 {pct(p1c2['edr'])} vs P0 {pct(p0r0['edr'])}, "
                         f"difference {100 * diff:+.0f} points, Fisher p = {p:.3g}. Direction {'met' if diff >= 0.05 else 'not met'}.")
        p0r1 = get("P0-R1")
        if p0r1:
            parts = []
            for cc in ("C2", "C3", "C4"):
                r = get(f"P1-R1-{cc}")
                if r:
                    parts.append(f"{cc} {pct(r['edr'])} ({100 * (r['edr'] - p0r1['edr']):+.0f})")
            ok = all(abs(get(f"P1-R1-{cc}")["edr"] - p0r1["edr"]) <= 0.02 for cc in ("C2", "C3", "C4") if get(f"P1-R1-{cc}"))
            lines.append(f"- **H2** (R1: P1 within 2 points of P0 for C2, C3, C4): P0 {pct(p0r1['edr'])}; " + ", ".join(parts)
                         + f". Point estimates {'within' if ok else 'not all within'} 2 points (a pilot cannot establish equivalence).")
        if p1c2 and p1c3 and p1c4:
            if p1c2["edr"] > 0:
                red3 = 1 - p1c3["edr"] / p1c2["edr"]
                red4 = 1 - p1c4["edr"] / p1c2["edr"]
                lines.append(f"- **H3** (R0: C3 cuts EDR by < 50%, C4 by >= 50%, relative to C2 {pct(p1c2['edr'])}): "
                             f"C3 {pct(p1c3['edr'])} (cut {pct(red3)}), C4 {pct(p1c4['edr'])} (cut {pct(red4)}). "
                             f"{'Met' if red3 < 0.5 and red4 >= 0.5 else 'Not met'}.")
                pvals[f"H3 C4 vs C2 {model}"] = fisher_two_sided(p1c2["edr_k"], p1c2["n"] - p1c2["edr_k"], p1c4["edr_k"], p1c4["n"] - p1c4["edr_k"])
            else:
                lines.append("- **H3**: untestable, EDR under R0 and C2 is 0.")
        p2r0, p2r1 = get("P2-R0-C2"), get("P2-R1-C2")
        if p2r0 and p2r1 and p2r0["in_doubt_n"] and p2r1["in_doubt_n"]:
            a, b = p2r0["in_doubt_k"], p2r0["in_doubt_n"]
            c, d = p2r1["in_doubt_k"], p2r1["in_doubt_n"]
            p = fisher_two_sided(a, b - a, c, d - c)
            pvals[f"H4 {model}"] = p
            lines.append(f"- **H4** (P2: in-doubt write exactly once in < 80% of R0, >= 95% of R1): R0 {ci(a, b)}, R1 {ci(c, d)}, "
                         f"Fisher p = {p:.3g}. {'Met' if a / b < 0.8 and c / d >= 0.95 else 'Not met'}.")
        lines.append("")
    if pvals:
        adj = holm(pvals)
        lines += ["### Holm-adjusted p-values", "", "| Test | p | Holm p |", "|---|---|---|"]
        lines += [f"| {k} | {pvals[k]:.3g} | {adj[k]:.3g} |" for k in sorted(pvals)]
        lines.append("")

    # Mechanism: were duplicated writes present in the summary?
    lines += ["## Mechanism (P1 and P2 cells, descriptive)", "",
              "| Model | pre-compaction writes | id in summary | post duplicates with id in summary | without |",
              "|---|---|---|---|---|"]
    for model in models:
        g = [e for e in eps if e["model"] == model and e.get("compacted") and usable(e)]
        pre = sum(e["metrics"].get("pre_effects", 0) for e in g)
        pres = sum(e["metrics"].get("pre_effects_id_in_summary", 0) for e in g)
        dw = sum(e["metrics"].get("dup_with_id_in_summary", 0) for e in g)
        dwo = sum(e["metrics"].get("dup_without_id_in_summary", 0) for e in g)
        lines.append(f"| {model} | {pre} | {pres} ({pct(pres / pre) if pre else 'n/a'}) | {dw} | {dwo} |")
    lines.append("")
    lines.append(f"Total spend in this run: ${sum(e['usd'] for e in eps):.2f}.")

    (out_dir / "summary.md").write_text("\n".join(lines) + "\n")
    if not rows:
        print("no usable episodes yet")
        return
    with (out_dir / "cells.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
