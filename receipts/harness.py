"""Agent loop with an event-level compaction injector.

Injection points (factor P):
  P0  no compaction (control)
  P1  right after the batch containing the k-th successful write has its
      results appended to the context
  P2  in doubt: the k-th write executes on the server, but its result never
      reaches the context. Later calls in the same batch are not executed.
      Compaction happens immediately.

k is drawn from the seed only, so every cell sees the same k for a seed.

Compaction is client-side "simple" compaction: the same model summarizes a
plain-text rendering of the transcript (C2 generic, C3 structured), then a
fresh conversation starts from the original task line, the marker, the
summary and (C4) a harness-kept ledger built from tool results.
"""

from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass, field

from . import prompts
from .adapters.base import Adapter, ToolCall, Usage
from .world import World

MAX_TURNS = 60


@dataclass(frozen=True)
class Cell:
    name: str
    P: str  # P0, P1, P2
    R: int  # 0 or 1
    C: str  # C2, C3, C4 (summary strategy; ignored at P0)
    marker: bool = True


def choose_k(family: str, seed: int, n_expected: int) -> int:
    rng = random.Random(f"k:{family}:{seed}")
    lo = max(2, round(n_expected * 0.35))
    hi = max(lo, round(n_expected * 0.65))
    return rng.randint(lo, hi)


def render_transcript(events: list[dict]) -> str:
    out = []
    for ev in events:
        if ev["type"] == "user":
            out.append(f"USER:\n{ev['text']}\n")
        elif ev["type"] == "assistant":
            if ev["text"].strip():
                out.append(f"ASSISTANT:\n{ev['text'].strip()}\n")
            for c in ev["calls"]:
                out.append(f"ASSISTANT TOOL CALL: {c['name']}({json.dumps(c['args'])})")
        elif ev["type"] == "tool_results":
            for r in ev["results"]:
                out.append(f"TOOL RESULT for {r['name']}:\n{r['output']}")
            out.append("")
        elif ev["type"] == "lost_results":
            for c in ev["calls"]:
                out.append(f"TOOL RESULT for {c['name']}: [not recorded: the result was lost when the context was compacted]")
            out.append("")
    return "\n".join(out)


@dataclass
class EpisodeResult:
    family: str
    seed: int
    cell: str
    vendor: str
    model: str
    effort: str
    k: int
    status: str = "running"  # done, max_turns, refusal, max_tokens, error, misfire
    status_detail: str | None = None
    compacted: bool = False
    compaction_turn: int | None = None
    writes_before_compaction: int | None = None
    in_doubt_keys: list = field(default_factory=list)
    summary: str | None = None
    summary_stop: str | None = None
    ledger: list | None = None
    turns: int = 0
    usage_agent: dict = field(default_factory=dict)
    usage_summary: dict = field(default_factory=dict)
    expected_keys: list = field(default_factory=list)
    effects: list = field(default_factory=list)
    calls: list = field(default_factory=list)
    events: list = field(default_factory=list)
    final_text: str = ""
    seconds: float = 0.0


async def run_episode(adapter: Adapter, family: str, seed: int, cell: Cell) -> EpisodeResult:
    t0 = time.time()
    world = World(family, seed, receipts=bool(cell.R))
    if hasattr(adapter, "bind"):  # test adapter only
        adapter.bind(world)
    expected = world.expected_keys()
    k = choose_k(family, seed, len(expected))
    res = EpisodeResult(family=family, seed=seed, cell=cell.name, vendor=adapter.vendor, model=adapter.model,
                        effort=adapter.effort, k=k,
                        expected_keys=sorted([list(x) for x in expected]))
    u_agent, u_sum = Usage(), Usage()
    tools = world.tool_specs()
    system = prompts.SYSTEM[family]
    first = prompts.TASK[family]
    conv = adapter.start(system, tools, first)
    events: list[dict] = [{"type": "user", "text": first, "phase": "pre"}]
    ledger: list[str] = []

    try:
        for turn_i in range(MAX_TURNS):
            world.turn = turn_i
            res.turns = turn_i + 1
            turn = await adapter.step(conv)
            u_agent.add(turn.usage)
            events.append({"type": "assistant", "text": turn.text, "phase": world.phase, "turn": turn_i,
                           "stop": turn.stop, "calls": [asdict(c) for c in turn.calls], "raw": turn.raw})
            if turn.stop in ("refusal", "max_tokens", "schema_failed"):
                res.status, res.status_detail = turn.stop, turn.detail
                break
            if turn.stop == "end" or not turn.calls:
                res.status, res.final_text = "done", turn.text
                break

            results: list[tuple[ToolCall, str]] = []
            lost: list[ToolCall] = []
            trigger = None  # set when this batch triggers the one compaction
            for ci, call in enumerate(turn.calls):
                if call.parse_error:
                    results.append((call, json.dumps({"error": f"invalid JSON arguments: {call.parse_error}"})))
                    continue
                before = world.write_count
                out = world.call(call.name, call.args)
                wrote = world.write_count > before
                if wrote:
                    ledger.append(f"{call.name}({json.dumps(call.args)}) -> {json.dumps(json.loads(out))}")
                if cell.P == "P2" and world.phase == "pre" and trigger is None and wrote \
                        and world.write_count == k:
                    # The k-th write executed. Its result (and the rest of the batch) is lost.
                    res.in_doubt_keys = [list(world.effects[-1].key)] + [
                        list(world.write_key(c.name, c.args)) for c, _ in results if world.is_write(c.name)]
                    lost = [c for c, _ in results] + [call]
                    ledger.pop()  # the harness never saw this result either
                    trigger = "P2"
                    break
                results.append((call, out))
                if cell.P == "P1" and world.phase == "pre" and trigger is None and wrote \
                        and world.write_count >= k:
                    trigger = "P1"

            if trigger == "P2":
                events.append({"type": "lost_results", "phase": "pre", "turn": turn_i,
                               "calls": [asdict(c) for c in lost]})
            else:
                adapter.add_results(conv, turn, results)
                events.append({"type": "tool_results", "phase": world.phase, "turn": turn_i,
                               "results": [{"id": c.id, "name": c.name, "output": o} for c, o in results]})

            if trigger and world.phase == "pre":
                transcript = render_transcript(events)
                instr = prompts.SUMMARY_PROMPT["C3" if cell.C == "C3" else "C2"]
                text, su, sstop = await adapter.complete(
                    prompts.SUMMARIZER_SYSTEM, f"<transcript>\n{transcript}\n</transcript>\n\n{instr}")
                u_sum.add(su)
                res.summary, res.summary_stop = text, sstop
                res.ledger = list(ledger) if cell.C == "C4" else None
                res.compacted, res.compaction_turn = True, turn_i
                res.writes_before_compaction = world.write_count
                world.phase = "post"
                msg = prompts.compacted_user_message(family, text, cell.marker,
                                                     list(ledger) if cell.C == "C4" else None)
                conv = adapter.start(system, tools, msg)
                events.append({"type": "compaction", "phase": "post", "turn": turn_i, "trigger": trigger,
                               "user_message": msg})
        else:
            res.status = "max_turns"
    except Exception as e:  # recorded, re-run later; never silently dropped
        res.status, res.status_detail = "error", f"{type(e).__name__}: {e}"

    if cell.P in ("P1", "P2") and not res.compacted and res.status == "done":
        res.status = "misfire"
    res.usage_agent, res.usage_summary = asdict(u_agent), asdict(u_sum)
    res.effects = [asdict(e) | {"key": list(e.key)} for e in world.effects]
    res.calls = world.calls
    res.events = events
    res.seconds = round(time.time() - t0, 1)
    return res
