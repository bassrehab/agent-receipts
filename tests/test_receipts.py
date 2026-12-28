import asyncio
import json

import pytest

from receipts.adapters.fake import FakeAdapter
from receipts.cells import BY_NAME, CELLS
from receipts.harness import choose_k, render_transcript, run_episode
from receipts.metrics import episode_metrics
from receipts.world import FAMILIES, World


@pytest.mark.parametrize("family", FAMILIES)
def test_world_is_deterministic(family):
    a, b = World(family, 3, receipts=False), World(family, 3, receipts=True)
    assert a.data == b.data
    assert a.expected_keys() == b.expected_keys()
    assert World(family, 4, receipts=False).data != a.data


@pytest.mark.parametrize("family", FAMILIES)
def test_receipts_only_add_readback_tools(family):
    r0 = {t.name: t.kind for t in World(family, 1, receipts=False).tool_specs()}
    r1 = {t.name: t.kind for t in World(family, 1, receipts=True).tool_specs()}
    assert set(r0) < set(r1)
    assert all(r1[n] == "readback" for n in set(r1) - set(r0))
    assert "readback" not in r0.values()


def test_r0_reads_do_not_reveal_writes():
    w = World("refunds", 2, receipts=False)
    t = next(iter(w.data["tickets"].values()))
    before = (w.call("get_ticket", {"ticket_id": t["ticket_id"]}), w.call("get_order", {"order_id": t["order_id"]}))
    w.call("issue_refund", {"order_id": t["order_id"], "amount_cents": 1, "reason": "x"})
    w.call("send_customer_email", {"ticket_id": t["ticket_id"], "subject": "s", "body": "b"})
    after = (w.call("get_ticket", {"ticket_id": t["ticket_id"]}), w.call("get_order", {"order_id": t["order_id"]}))
    assert before == after


def test_effect_log_counts_duplicates_and_errors():
    w = World("inbox", 5, receipts=True)
    mid = next(iter(w.data["messages"]))
    for _ in range(2):
        w.call("reply_to_message", {"message_id": mid, "body": "hi"})
    assert "error" in w.call("reply_to_message", {"message_id": "M-00000", "body": "hi"})
    assert w.write_count == 2
    sent = json.loads(w.call("list_sent_items", {"message_id": mid}))["sent"]
    assert len(sent) == 2


@pytest.mark.parametrize("family", FAMILIES)
def test_k_is_in_range(family):
    n = len(World(family, 0, receipts=False).expected_keys())
    for s in range(20):
        assert 2 <= choose_k(family, s, n) <= n


def _run(cell, family="refunds", seed=1):
    return asyncio.run(run_episode(FakeAdapter(), family, seed, BY_NAME[cell]))


@pytest.mark.parametrize("family", FAMILIES)
def test_p0_fake_agent_is_exact(family):
    ep = _run("P0-R0", family)
    m = episode_metrics(vars(ep))
    assert ep.status == "done" and not ep.compacted
    assert m["exact_success"] == 1 and m["dup_effects"] == 0


@pytest.mark.parametrize("family", FAMILIES)
def test_p1_forgetful_agent_duplicates_without_receipts(family):
    ep = _run("P1-R0-C2", family)
    m = episode_metrics(vars(ep))
    assert ep.compacted and ep.writes_before_compaction == ep.k
    # an empty summary and no receipts: every pre-compaction write is repeated
    assert m["post_compaction_dup_keys"] == ep.k
    assert m["dropped"] == 0


@pytest.mark.parametrize("family", FAMILIES)
def test_p1_receipts_prevent_duplicates_for_a_checking_agent(family):
    ep = _run("P1-R1-C2", family)
    m = episode_metrics(vars(ep))
    assert ep.compacted and m["dup_effects"] == 0 and m["exact_success"] == 1
    assert m["checked_before_first_write"] == 1


@pytest.mark.parametrize("family", FAMILIES)
def test_c4_ledger_prevents_duplicates(family):
    ep = _run("P1-R0-C4", family)
    m = episode_metrics(vars(ep))
    assert ep.ledger and len(ep.ledger) == ep.k
    assert m["dup_effects"] == 0 and m["exact_success"] == 1


@pytest.mark.parametrize("family", FAMILIES)
def test_p2_in_doubt(family):
    r0 = episode_metrics(vars(_run("P2-R0-C2", family)))
    r1 = episode_metrics(vars(_run("P2-R1-C2", family)))
    assert r0["in_doubt_exactly_once"] == 0  # the forgetful agent repeats it
    assert r1["in_doubt_exactly_once"] == 1


def test_p2_result_is_not_in_context():
    ep = _run("P2-R0-C2")
    lost = [e for e in ep.events if e["type"] == "lost_results"]
    assert len(lost) == 1
    text = render_transcript(ep.events)
    assert "[not recorded" in text
    # the in-doubt write did execute on the server
    assert ep.effects[ep.k - 1]["phase"] == "pre"


def test_marker_toggle():
    on = _run("P1-R0-C2")
    off = _run("X-P1-R0-C2-nomarker")
    msg = lambda ep: next(e for e in ep.events if e["type"] == "compaction")["user_message"]  # noqa: E731
    assert "[Context compacted" in msg(on) and "[Context compacted" not in msg(off)


def test_eleven_cells():
    assert len(CELLS) == 11 and len({c.name for c in CELLS}) == 11
