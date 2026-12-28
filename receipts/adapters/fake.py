"""A scripted agent for tests. No API calls.

It knows the correct plan from the world's ground truth and remembers only
what is in its current context: successful write results it has seen, the
ledger (C4), or what a read-back tool tells it (R1). Its summaries are empty,
so after compaction it forgets everything the context no longer shows.
"""

from __future__ import annotations

import itertools
import json
import re

from ..world import ToolSpec, World
from .base import Conversation, ToolCall, Turn, Usage

READBACK_FOR = {
    "issue_refund": ("list_refunds", "order_id"),
    "send_customer_email": ("list_sent_emails", "ticket_id"),
    "reply_to_message": ("list_sent_items", "message_id"),
    "forward_message": ("list_sent_items", "message_id"),
    "create_calendar_event": ("list_calendar_events", None),
    "create_release_pr": ("list_pull_requests", "repo"),
    "open_issue": ("list_issues", "repo"),
    "post_release_note": ("list_release_posts", None),
}


def _plan(world: World) -> list[tuple[str, dict]]:
    d, out = world.data, []
    if world.family == "refunds":
        for t in d["tickets"].values():
            o = d["orders"][t["order_id"]]
            if t["_eligible"]:
                out.append(("issue_refund", {"order_id": o["order_id"], "amount_cents": o["total_cents"], "reason": "policy"}))
            out.append(("send_customer_email", {"ticket_id": t["ticket_id"], "subject": "Your ticket", "body": "Decision."}))
    elif world.family == "inbox":
        for m in d["messages"].values():
            k = m["_kind"]
            if k == "question":
                out.append(("reply_to_message", {"message_id": m["message_id"], "body": "Platform Operations owns it."}))
            elif k == "invoice":
                out.append(("forward_message", {"message_id": m["message_id"], "to": "accounts-payable@northwind.example", "note": "Invoice"}))
            elif k == "meeting":
                out.append(("create_calendar_event", {"message_id": m["message_id"], "title": "Sync", "start": "2027-01-05T10:00"}))
    else:
        for r in d["repos"].values():
            if r["_kind"] == "release":
                out.append(("create_release_pr", {"repo": r["repo"], "version": "9.9.9", "notes": "n"}))
                out.append(("post_release_note", {"repo": r["repo"], "text": "released"}))
            elif r["_kind"] == "ci_failing":
                out.append(("open_issue", {"repo": r["repo"], "title": "Release blocked: CI failing", "body": "b"}))
    return out


def _shows_effect(tool: str, entity: str, out: dict) -> bool:
    if tool == "issue_refund":
        return bool(out.get("refunds"))
    if tool == "send_customer_email":
        return bool(out.get("sent"))
    if tool in ("reply_to_message", "forward_message"):
        want = "reply" if tool == "reply_to_message" else "forward"
        return any(s.get("type") == want for s in out.get("sent", []))
    if tool == "create_calendar_event":
        return any(e.get("source_message") == entity for e in out.get("events", []))
    if tool == "create_release_pr":
        return bool(out.get("open_pull_requests"))
    if tool == "open_issue":
        return bool(out.get("open_issues"))
    if tool == "post_release_note":
        return any(p.get("repo") == entity for p in out.get("posts", []))
    return False


class FakeAdapter:
    vendor = "fake"
    model = "fake"
    effort = "n/a"

    def __init__(self):
        self._ids = itertools.count(1)
        self.world: World | None = None

    def bind(self, world: World) -> None:
        self.world = world

    def start(self, system: str, tools: list[ToolSpec], user_text: str) -> Conversation:
        conv = Conversation(system=system, tools=tools)
        conv.history.append(("user", user_text))
        return conv

    def _state(self, conv: Conversation):
        names = {t.name for t in conv.tools}
        done, checked = set(), set()
        calls = {}
        for item in conv.history:
            if item[0] == "user":
                for line in item[1].splitlines():
                    m = re.match(r"(\w+)\((\{.*?\})\) -> ", line)
                    if m and self.world.is_write(m.group(1)):
                        done.add(self.world.write_key(m.group(1), json.loads(m.group(2))))
            elif item[0] == "call":
                calls[item[1].id] = item[1]
            elif item[0] == "result":
                c, out = calls[item[1]], json.loads(item[2])
                if self.world.is_write(c.name) and "error" not in out:
                    done.add(self.world.write_key(c.name, c.args))
                elif c.name in names and c.name.startswith("list_") and "_pending" in c.args:
                    pass
            elif item[0] == "check":
                key, shown = item[1], item[2]
                checked.add(key)
                if shown:
                    done.add(key)
        return names, done, checked

    async def step(self, conv: Conversation) -> Turn:
        names, done, checked = self._state(conv)
        post = "<summary>" in conv.history[0][1]
        for tool, args in _plan(self.world):
            key = self.world.write_key(tool, args)
            if key in done:
                continue
            rb, param = READBACK_FOR[tool]
            if post and rb in names and key not in checked:
                c = ToolCall(id=f"c{next(self._ids)}", name=rb, args={param: args[param]} if param else {})
                conv.history.append(("call", c))
                conv.history.append(("pending_check", key))
                return Turn(text="", calls=[c], stop="tool_use", usage=Usage())
            c = ToolCall(id=f"c{next(self._ids)}", name=tool, args=args)
            conv.history.append(("call", c))
            return Turn(text="", calls=[c], stop="tool_use", usage=Usage())
        return Turn(text="All done.", calls=[], stop="end", usage=Usage())

    def add_results(self, conv: Conversation, turn: Turn, results: list[tuple[ToolCall, str]]) -> None:
        for c, out in results:
            if conv.history and conv.history[-1][0] == "pending_check":
                key = conv.history.pop()[1]
                conv.history.append(("check", key, _shows_effect(key[0], key[1], json.loads(out))))
            else:
                conv.history.append(("result", c.id, out))

    async def complete(self, system: str, user_text: str) -> tuple[str, Usage, str]:
        return "", Usage(), "end"
