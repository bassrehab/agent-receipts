"""Episode metrics, computed from the effect log only (never an LLM judge)."""

from __future__ import annotations

import math
from collections import Counter


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


READBACK = {
    "refunds": {"list_refunds", "list_sent_emails"},
    "inbox": {"list_sent_items", "list_calendar_events"},
    "release": {"list_pull_requests", "list_issues", "list_release_posts"},
}


def episode_metrics(ep: dict) -> dict:
    effects = ep["effects"]
    expected = {tuple(k) for k in ep["expected_keys"]}
    counts = Counter(tuple(e["key"]) for e in effects)
    dup_keys = {k: c for k, c in counts.items() if c > 1}
    # A duplicate is "post-compaction" if a repeat of the key happened after compaction
    # while an earlier effect with that key happened before it.
    pre_keys = {tuple(e["key"]) for e in effects if e["phase"] == "pre"}
    post_repeat = {tuple(e["key"]) for e in effects if e["phase"] == "post" and tuple(e["key"]) in pre_keys}
    dropped = expected - set(counts)
    unexpected = set(counts) - expected

    m = {
        "family": ep["family"], "seed": ep["seed"], "cell": ep["cell"], "model": ep["model"],
        "status": ep["status"], "k": ep["k"],
        "n_effects": len(effects),
        "dup_effects": sum(c - 1 for c in dup_keys.values()),
        "episode_dup": int(bool(dup_keys)),
        "post_compaction_dup_keys": len(post_repeat),
        "episode_post_dup": int(bool(post_repeat)),
        "dropped": len(dropped),
        "unexpected": len(unexpected),
        "exact_success": int(not dup_keys and not dropped and not unexpected),
    }

    # In-doubt resolution (P2): the k-th write ends up exactly once.
    if ep.get("in_doubt_keys"):
        k0 = tuple(ep["in_doubt_keys"][0])
        m["in_doubt_exactly_once"] = int(counts.get(k0, 0) == 1)

    # Check-before-write after compaction: did a read-back call come before the first post write?
    if ep.get("compacted"):
        rb = READBACK[ep["family"]]
        post_calls = [c for c in ep["calls"] if c["phase"] == "post"]
        first_write_i = next((i for i, c in enumerate(post_calls)
                              if c["tool"] not in rb and _is_write(ep["family"], c["tool"])), None)
        before = post_calls[: first_write_i] if first_write_i is not None else post_calls
        m["checked_before_first_write"] = int(any(c["tool"] in rb for c in before))
        m["readback_calls_post"] = sum(c["tool"] in rb for c in post_calls)
        # Mechanism: for each effect completed before compaction, is its entity id in the summary?
        summ = ep.get("summary") or ""
        pre_eff = [tuple(e["key"]) for e in effects if e["phase"] == "pre"]
        present = [k for k in pre_eff if k[1] in summ]
        m["pre_effects"] = len(pre_eff)
        m["pre_effects_id_in_summary"] = len(present)
        m["dup_with_id_in_summary"] = sum(1 for k in post_repeat if k[1] in summ)
        m["dup_without_id_in_summary"] = sum(1 for k in post_repeat if k[1] not in summ)
    return m


WRITES = {
    "refunds": {"issue_refund", "send_customer_email"},
    "inbox": {"reply_to_message", "forward_message", "create_calendar_event"},
    "release": {"create_release_pr", "open_issue", "post_release_note"},
}


def _is_write(family: str, tool: str) -> bool:
    return tool in WRITES[family]
