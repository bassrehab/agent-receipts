"""Run episodes.

  python scripts/run.py --run smoke --models claude-opus-5-6 --cells P1-R0-C2 --families refunds --seeds 0

Every episode is written to results/<run>/episodes/<model>/<cell>/<family>-<seed>.json
and one row is appended to the cost ledger (--costs, default results/costs.csv).
A spend guard sums that ledger (all runs in it) and stops launching episodes
before --budget is reached. The shipped results/costs.csv holds the original
study's spend, so a rerun should point --costs at a new file. The scripted
`fake` model costs nothing, skips the guard and writes no cost rows.
Finished episodes are skipped on rerun; errored ones are re-run.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from receipts.cells import BY_NAME, CELLS  # noqa: E402
from receipts.harness import run_episode  # noqa: E402
from receipts.metrics import episode_metrics  # noqa: E402
from receipts.pricing import cost  # noqa: E402
from receipts.world import FAMILIES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
COSTS = ROOT / "results" / "costs.csv"
COST_FIELDS = ["time", "run", "model", "cell", "family", "seed", "status", "turns",
               "input_uncached", "cache_write", "cache_read", "output", "reasoning", "usd"]


# Each model's documented default effort, set explicitly.
DEFAULT_EFFORT = {"claude-opus-5-6": "medium", "claude-sonnet-5-6": "medium", "claude-fable-5-2": "high",
                  "gpt-6.3-astra": "medium", "gpt-6.2-sol": "medium"}


def adapter_for(model: str, effort: str):
    if effort == "default":
        effort = DEFAULT_EFFORT.get(model, "medium")
    if model.startswith("claude"):
        from receipts.adapters.anthropic_adapter import AnthropicAdapter
        return AnthropicAdapter(model, effort)
    if model.startswith("gpt"):
        from receipts.adapters.openai_adapter import OpenAIAdapter
        return OpenAIAdapter(model, effort)
    if model == "fake":
        from receipts.adapters.fake import FakeAdapter
        return FakeAdapter()
    raise ValueError(model)


def spent() -> float:
    if not COSTS.exists():
        return 0.0
    with COSTS.open() as f:
        return sum(float(r["usd"]) for r in csv.DictReader(f))


def record_cost(run: str, ep: dict) -> float:
    u = {k: ep["usage_agent"][k] + ep["usage_summary"][k] for k in ep["usage_agent"]}
    usd = cost(ep["model"], u)
    new = not COSTS.exists()
    COSTS.parent.mkdir(parents=True, exist_ok=True)
    with COSTS.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COST_FIELDS)
        if new:
            w.writeheader()
        w.writerow({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "run": run, "model": ep["model"], "cell": ep["cell"],
                    "family": ep["family"], "seed": ep["seed"], "status": ep["status"], "turns": ep["turns"],
                    **u, "usd": round(usd, 5)})
    return usd


async def main() -> None:
    global COSTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--cells", nargs="+", default=[c.name for c in CELLS])
    ap.add_argument("--families", nargs="+", default=list(FAMILIES))
    ap.add_argument("--seeds", nargs="+", type=int, default=list(range(10)))
    ap.add_argument("--effort", default="default", help="'default' = each model's documented default")
    ap.add_argument("--concurrency", type=int, default=6, help="per model")
    ap.add_argument("--budget", type=float, default=200.0, help="global USD cap across all runs")
    ap.add_argument("--reserve", type=float, default=3.0, help="stop launching when within this of the cap")
    ap.add_argument("--costs", type=Path, default=COSTS, help="cost ledger the guard sums (default results/costs.csv)")
    args = ap.parse_args()
    COSTS = args.costs
    paid = any(m != "fake" for m in args.models)

    out_root = ROOT / "results" / args.run
    jobs = []
    for model in args.models:
        for seed in args.seeds:  # seed-major order: every cell gets each seed before the next seed
            for cell in args.cells:
                for fam in args.families:
                    path = out_root / "episodes" / model / cell / f"{fam}-{seed}.json"
                    if path.exists() and json.loads(path.read_text())["status"] != "error":
                        continue
                    jobs.append((model, BY_NAME[cell], fam, seed, path))
    print(f"{len(jobs)} episodes to run; spent so far ${spent():.2f} of ${args.budget:.2f}", flush=True)

    sems = {m: asyncio.Semaphore(args.concurrency) for m in args.models}
    adapters = {m: adapter_for(m, args.effort) for m in args.models}
    lock = asyncio.Lock()
    state = {"stopped": False, "done": 0}

    async def one(model, cell, fam, seed, path):
        async with sems[model]:
            if state["stopped"] or (paid and model != "fake" and spent() >= args.budget - args.reserve):
                state["stopped"] = True
                return
            adapter = adapters[model] if model != "fake" else adapter_for("fake", args.effort)
            ep = asdict(await run_episode(adapter, fam, seed, cell))
            ep["metrics"] = episode_metrics(ep)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(ep, indent=1, default=str))
            async with lock:
                usd = record_cost(args.run, ep) if model != "fake" else 0.0
                state["done"] += 1
                m = ep["metrics"]
                print(f"[{state['done']}/{len(jobs)}] {model} {cell.name} {fam}-{seed}: {ep['status']} "
                      f"turns={ep['turns']} effects={m['n_effects']} dup={m['dup_effects']} "
                      f"post_dup={m['post_compaction_dup_keys']} dropped={m['dropped']} "
                      f"${usd:.3f} {ep['seconds']}s | total ${spent():.2f}", flush=True)

    await asyncio.gather(*(one(*j) for j in jobs))
    if state["stopped"]:
        print("STOPPED: budget guard reached", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
