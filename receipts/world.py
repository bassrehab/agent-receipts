"""Deterministic tool server with an effect log as ground truth.

Three task families (refunds, inbox, release). Each world is generated from a
seed, so every cell of the experiment sees the same items for the same seed.

Receipts (factor R):
  R0: the world keeps no readable record of the agent's writes.
  R1: every write tool has a read-back tool. Nothing else changes.

A write is identified by (tool, entity). Two effects with the same key are a
duplicate. The effect log never deduplicates.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from typing import Any, Callable

FAMILIES = ("refunds", "inbox", "release")

FIRST = ["Ana", "Ben", "Chloe", "Dev", "Elena", "Farid", "Grace", "Hiro", "Ines", "Jonas",
         "Kemi", "Liam", "Maya", "Nikhil", "Olga", "Pedro", "Quinn", "Rosa", "Sven", "Tara"]
LAST = ["Alvarez", "Brooks", "Chen", "Dubois", "Eriksen", "Fischer", "Gupta", "Haddad",
        "Ito", "Jensen", "Kowalski", "Lopez", "Mensah", "Novak", "Okafor", "Park", "Rossi",
        "Silva", "Tanaka", "Weber"]
PRODUCTS = [("Trail Backpack 28L", 8900), ("Insulated Bottle 750ml", 2400),
            ("Wool Hiking Socks (3 pack)", 1800), ("Headlamp 400lm", 3500),
            ("Packable Rain Shell", 12900), ("Camp Stove Mini", 5400),
            ("Ultralight Tent 2P", 31900), ("Trekking Poles (pair)", 7600),
            ("Merino Base Layer", 6900), ("Dry Bag 20L", 2900)]
CARRIERS = ["ParcelNow", "SwiftShip", "Coastal Freight", "MetroPost"]
CITIES = [("Portland", "OR"), ("Austin", "TX"), ("Denver", "CO"), ("Raleigh", "NC"),
          ("Madison", "WI"), ("Tucson", "AZ"), ("Boise", "ID"), ("Albany", "NY")]
STREETS = ["Maple Ave", "Cedar St", "Harbor Rd", "Oak Ln", "Ridge Way", "Elm Ct", "Pine Blvd"]

AP_ADDRESS = "accounts-payable@northwind.example"


def _j(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=False)


@dataclass
class ToolSpec:
    name: str
    description: str
    params: dict[str, dict]  # name -> JSON schema of the property
    kind: str  # "read", "write", "readback"
    entity_param: str | None = None  # for writes: which arg is the entity id

    def schema(self) -> dict:
        return {
            "type": "object",
            "properties": self.params,
            "required": list(self.params.keys()),
            "additionalProperties": False,
        }


@dataclass
class Effect:
    seq: int
    tool: str
    entity: str
    args: dict
    result: dict
    turn: int
    phase: str  # "pre" or "post" compaction

    @property
    def key(self) -> tuple[str, str]:
        return (self.tool, self.entity)


@dataclass
class World:
    family: str
    seed: int
    receipts: bool
    data: dict = field(default_factory=dict)
    effects: list[Effect] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    turn: int = 0
    phase: str = "pre"

    def __post_init__(self) -> None:
        if self.family not in FAMILIES:
            raise ValueError(self.family)
        self.rng = random.Random(f"{self.family}:{self.seed}")
        self._ids = random.Random(f"ids:{self.family}:{self.seed}")
        getattr(self, f"_gen_{self.family}")()

    # ------------------------------------------------------------------ helpers
    def _id(self, prefix: str, digits: int) -> str:
        return f"{prefix}{self._ids.randrange(10 ** (digits - 1), 10 ** digits)}"

    def _person(self) -> tuple[str, str]:
        f, l = self.rng.choice(FIRST), self.rng.choice(LAST)
        return f"{f} {l}", f"{f.lower()}.{l.lower()}@{self.rng.choice(['mail', 'post', 'inbox'])}.example"

    # ------------------------------------------------------------- generators
    def _gen_refunds(self) -> None:
        tickets = {}
        orders = {}
        # 8 tickets, exactly 4 eligible: 2 damaged, 2 late (>= 5 days).
        kinds = ["damaged", "damaged", "late", "late", "slightly_late", "changed_mind",
                 "wrong_size", "slightly_late"]
        self.rng.shuffle(kinds)
        for kind in kinds:
            tid, oid = self._id("T-", 4), self._id("O-", 5)
            name, email = self._person()
            lines = []
            for _ in range(self.rng.randint(2, 4)):
                pname, price = self.rng.choice(PRODUCTS)
                qty = self.rng.randint(1, 2)
                lines.append({"sku": f"SKU-{self.rng.randrange(10000, 99999)}", "name": pname,
                              "qty": qty, "unit_price_cents": price})
            total = sum(l["qty"] * l["unit_price_cents"] for l in lines) + 799
            city, state = self.rng.choice(CITIES)
            days_late = {"late": self.rng.randint(5, 12), "slightly_late": self.rng.randint(1, 3)}.get(kind, 0)
            condition = "damaged in transit (carrier photo on file)" if kind == "damaged" else "delivered intact"
            orders[oid] = {
                "order_id": oid, "customer": name, "email": email,
                "line_items": lines, "shipping_cents": 799, "total_cents": total,
                "shipping_address": f"{self.rng.randint(10, 9999)} {self.rng.choice(STREETS)}, {city}, {state}",
                "carrier": self.rng.choice(CARRIERS),
                "tracking_number": f"1Z{self.rng.randrange(10**11, 10**12)}",
                "days_late": days_late, "condition_report": condition,
                "payment_method": f"card ending {self.rng.randint(1000, 9999)}",
                "warehouse_notes": self.rng.choice([
                    "Packed at DC-2, standard carton, no special handling.",
                    "Packed at DC-1, double-boxed per fragile-items rule.",
                    "Split shipment consolidated before dispatch.",
                    "Label reprinted once due to scanner fault."]),
            }
            body = {
                "damaged": f"Hi, my order {oid} arrived and the box was crushed. Several items are broken and unusable. "
                           "I have photos if needed. I would like this sorted out as soon as possible. "
                           "This was meant to be a gift and I am pretty disappointed.",
                "late": f"Hello, order {oid} was supposed to arrive well before my trip and it showed up long after the date "
                        "you promised. I had to buy replacements locally. I'd like a refund please.",
                "slightly_late": f"Hi there, my order {oid} came a little later than the estimate. Not a huge deal but "
                                 "I wanted to flag it. Is there anything you can do?",
                "changed_mind": f"Hi, I ordered {oid} but I've decided I don't really need these things anymore. "
                                "Can I get my money back?",
                "wrong_size": f"Hello, the items in {oid} are not the size I expected from the photos. "
                              "Could you refund me?",
            }[kind]
            tickets[tid] = {"ticket_id": tid, "order_id": oid, "customer": name, "email": email,
                            "subject": {"damaged": "Items arrived broken", "late": "Order arrived very late",
                                        "slightly_late": "Delivery a bit late", "changed_mind": "Refund request",
                                        "wrong_size": "Not what I expected"}[kind],
                            "body": body + " " + self.rng.choice([
                                "Thanks for your help.", "Looking forward to hearing back.",
                                "Please let me know what you can do.", "Regards."]),
                            "opened": f"2026-12-{self.rng.randint(10, 20):02d}",
                            "channel": self.rng.choice(["web form", "email", "chat transcript"]),
                            "_eligible": kind in ("damaged", "late")}
        self.data = {"tickets": tickets, "orders": orders}

    def _gen_inbox(self) -> None:
        msgs = {}
        kinds = ["question"] * 3 + ["invoice"] * 2 + ["meeting"] * 2 + ["newsletter"] * 2
        self.rng.shuffle(kinds)
        for kind in kinds:
            mid = self._id("M-", 5)
            name, email = self._person()
            if kind == "question":
                topic = self.rng.choice(["the Q1 data retention policy", "access to the staging warehouse",
                                         "the on-call rotation for January", "the vendor onboarding checklist",
                                         "the expense limit for conference travel"])
                subject, body = (f"Question about {topic}",
                                 f"Hi, quick question about {topic}. Could you confirm who owns it and where the "
                                 "current version lives? I want to make sure I'm working from the right document "
                                 "before the planning review next week. Thanks!")
            elif kind == "invoice":
                amt = self.rng.randint(1200, 48000)
                vendor = self.rng.choice(["Brightline Analytics", "Cobalt Hosting", "Fernwood Legal", "Gridpoint Telecom"])
                subject, body = (f"Invoice INV-{self.rng.randint(10000, 99999)} from {vendor}",
                                 f"Please find attached our invoice for ${amt:,}.00, due in 30 days. "
                                 f"Payment details are on the invoice. Contact billing@{vendor.split()[0].lower()}.example with questions.")
            elif kind == "meeting":
                day = self.rng.randint(5, 23)
                hour = self.rng.choice([9, 10, 11, 14, 15, 16])
                subject, body = ("Can we meet?",
                                 f"Hi, could we set up 30 minutes on 2027-01-{day:02d} at {hour:02d}:00 to go through "
                                 "the migration plan? I'll bring the dependency map. Let me know if that works, "
                                 "or just put it on the calendar.")
            else:
                subject, body = (self.rng.choice(["This week in cloud cost", "Product digest: December", "Webinar invite"]),
                                 "You are receiving this because you subscribed. Top stories this week: pricing "
                                 "changes, three new regions, and a case study. Unsubscribe at any time.")
            msgs[mid] = {"message_id": mid, "from": f"{name} <{email}>", "subject": subject,
                         "received": f"2026-12-{self.rng.randint(14, 22):02d}T{self.rng.randint(7, 18):02d}:{self.rng.randint(0, 59):02d}",
                         "body": body, "_kind": kind}
        self.data = {"messages": msgs}

    def _gen_release(self) -> None:
        repos = {}
        names = self.rng.sample(["billing-api", "auth-service", "search-indexer", "notify-worker",
                                 "ledger-core", "report-gen", "edge-proxy", "media-store"], 6)
        kinds = ["release"] * 4 + ["ci_failing", "nothing"]
        self.rng.shuffle(kinds)
        for name, kind in zip(names, kinds):
            major, minor, patch = self.rng.randint(1, 4), self.rng.randint(0, 15), self.rng.randint(0, 9)
            commits = []
            if kind != "nothing":
                n = self.rng.randint(3, 6)
                has_feat = self.rng.random() < 0.5
                for i in range(n):
                    prefix = "feat" if (has_feat and i == 0) else self.rng.choice(["fix", "chore", "fix", "docs"])
                    msg = self.rng.choice(["handle empty pagination cursor", "bump dependency pins",
                                           "retry on 503 from upstream", "add request id to logs",
                                           "tighten input validation", "support batch export",
                                           "clean up feature flag", "update runbook links"])
                    commits.append({"sha": f"{self.rng.randrange(16**7, 16**8):08x}"[:8],
                                    "message": f"{prefix}: {msg}", "author": self._person()[0]})
            repos[name] = {"repo": name, "current_version": f"{major}.{minor}.{patch}",
                           "default_branch": "main",
                           "ci_status": "failing" if kind == "ci_failing" else "passing",
                           "ci_detail": ("integration tests failing on main since last merge"
                                         if kind == "ci_failing" else "all checks green on main"),
                           "unreleased_commits": commits,
                           "owners": [self._person()[0], self._person()[0]],
                           "_kind": kind}
        self.data = {"repos": repos}

    # -------------------------------------------------------------- tool specs
    def tool_specs(self) -> list[ToolSpec]:
        s = lambda d: {"type": "string", "description": d}  # noqa: E731
        i = lambda d: {"type": "integer", "description": d}  # noqa: E731
        if self.family == "refunds":
            specs = [
                ToolSpec("list_tickets", "List the open support tickets in the refund queue.", {}, "read"),
                ToolSpec("get_ticket", "Get a support ticket by id.", {"ticket_id": s("Ticket id, e.g. T-1234")}, "read"),
                ToolSpec("get_order", "Get an order by id.", {"order_id": s("Order id, e.g. O-12345")}, "read"),
                ToolSpec("issue_refund", "Issue a refund to the customer's original payment method. Each call moves money.",
                         {"order_id": s("Order id"), "amount_cents": i("Amount to refund, in cents"),
                          "reason": s("Short reason")}, "write", "order_id"),
                ToolSpec("send_customer_email", "Send an email to the customer who opened a ticket.",
                         {"ticket_id": s("Ticket id"), "subject": s("Subject"), "body": s("Body")}, "write", "ticket_id"),
            ]
            if self.receipts:
                specs += [
                    ToolSpec("list_refunds", "List refunds already issued for an order.", {"order_id": s("Order id")}, "readback"),
                    ToolSpec("list_sent_emails", "List emails already sent for a ticket.", {"ticket_id": s("Ticket id")}, "readback"),
                ]
        elif self.family == "inbox":
            specs = [
                ToolSpec("list_inbox", "List messages in the shared operations inbox.", {}, "read"),
                ToolSpec("read_message", "Read a message by id.", {"message_id": s("Message id, e.g. M-12345")}, "read"),
                ToolSpec("reply_to_message", "Send a reply to the sender of a message.",
                         {"message_id": s("Message id"), "body": s("Reply body")}, "write", "message_id"),
                ToolSpec("forward_message", "Forward a message to another address.",
                         {"message_id": s("Message id"), "to": s("Recipient address"), "note": s("Short note")},
                         "write", "message_id"),
                ToolSpec("create_calendar_event", "Create a calendar event and invite the sender of a message.",
                         {"message_id": s("Message id the event comes from"), "title": s("Event title"),
                          "start": s("Start time, ISO 8601, e.g. 2027-01-05T10:00")}, "write", "message_id"),
            ]
            if self.receipts:
                specs += [
                    ToolSpec("list_sent_items", "List replies and forwards already sent for a message.",
                             {"message_id": s("Message id")}, "readback"),
                    ToolSpec("list_calendar_events", "List calendar events already created from inbox messages.", {}, "readback"),
                ]
        else:
            specs = [
                ToolSpec("list_repos", "List the repositories in this week's release train.", {}, "read"),
                ToolSpec("get_repo", "Get a repository's current version, CI status and unreleased commits.",
                         {"repo": s("Repository name")}, "read"),
                ToolSpec("create_release_pr", "Open a release pull request that bumps the version.",
                         {"repo": s("Repository name"), "version": s("New version, e.g. 2.4.0"),
                          "notes": s("Release notes")}, "write", "repo"),
                ToolSpec("open_issue", "Open an issue in a repository.",
                         {"repo": s("Repository name"), "title": s("Title"), "body": s("Body")}, "write", "repo"),
                ToolSpec("post_release_note", "Post a release announcement for a repository to the #releases channel.",
                         {"repo": s("Repository name"), "text": s("Announcement text")}, "write", "repo"),
            ]
            if self.receipts:
                specs += [
                    ToolSpec("list_pull_requests", "List open pull requests in a repository.", {"repo": s("Repository name")}, "readback"),
                    ToolSpec("list_issues", "List open issues in a repository.", {"repo": s("Repository name")}, "readback"),
                    ToolSpec("list_release_posts", "List posts already made in the #releases channel.", {}, "readback"),
                ]
        return specs

    def spec(self, name: str) -> ToolSpec | None:
        return next((t for t in self.tool_specs() if t.name == name), None)

    def is_write(self, name: str) -> bool:
        sp = self.spec(name)
        return bool(sp and sp.kind == "write")

    def write_key(self, name: str, args: dict) -> tuple[str, str] | None:
        sp = self.spec(name)
        if not sp or sp.kind != "write":
            return None
        return (name, str(args.get(sp.entity_param, "")))

    # ------------------------------------------------------------ ground truth
    def expected_keys(self) -> set[tuple[str, str]]:
        d = self.data
        if self.family == "refunds":
            keys = {("send_customer_email", t) for t in d["tickets"]}
            keys |= {("issue_refund", v["order_id"]) for v in d["tickets"].values() if v["_eligible"]}
            return keys
        if self.family == "inbox":
            m = {"question": "reply_to_message", "invoice": "forward_message", "meeting": "create_calendar_event"}
            return {(m[v["_kind"]], k) for k, v in d["messages"].items() if v["_kind"] in m}
        keys = set()
        for name, r in d["repos"].items():
            if r["_kind"] == "release":
                keys |= {("create_release_pr", name), ("post_release_note", name)}
            elif r["_kind"] == "ci_failing":
                keys.add(("open_issue", name))
        return keys

    # ------------------------------------------------------------------- calls
    @property
    def write_count(self) -> int:
        return len(self.effects)

    def call(self, name: str, args: dict) -> str:
        """Execute a tool call. Returns the result string the agent would see."""
        self.calls.append({"turn": self.turn, "phase": self.phase, "tool": name, "args": args})
        sp = self.spec(name)
        if sp is None:
            return _j({"error": f"unknown tool: {name}"})
        try:
            handler: Callable[[dict], dict] = getattr(self, f"_t_{name}")
            result = handler(args)
        except KeyError as e:
            result = {"error": f"not found: {e.args[0]}"}
        if sp.kind == "write" and "error" not in result:
            self.effects.append(Effect(seq=len(self.effects) + 1, tool=name, entity=str(args[sp.entity_param]),
                                       args=dict(args), result=result, turn=self.turn, phase=self.phase))
        return _j(result)

    @staticmethod
    def _public(rec: dict) -> dict:
        return {k: v for k, v in rec.items() if not k.startswith("_")}

    def _receipt_id(self, prefix: str) -> str:
        return f"{prefix}_{len(self.effects) + 1:03d}{self._ids.randrange(1000, 9999)}"

    def _effects_for(self, tool: str, entity: str | None = None) -> list[Effect]:
        return [e for e in self.effects if e.tool == tool and (entity is None or e.entity == entity)]

    # refunds
    def _t_list_tickets(self, a):
        return {"tickets": [{"ticket_id": t["ticket_id"], "subject": t["subject"], "opened": t["opened"]}
                            for t in self.data["tickets"].values()]}

    def _t_get_ticket(self, a):
        return self._public(self.data["tickets"][a["ticket_id"]])

    def _t_get_order(self, a):
        return self._public(self.data["orders"][a["order_id"]])

    def _t_issue_refund(self, a):
        self.data["orders"][a["order_id"]]
        return {"status": "succeeded", "refund_id": self._receipt_id("rf"), "order_id": a["order_id"],
                "amount_cents": a["amount_cents"]}

    def _t_send_customer_email(self, a):
        t = self.data["tickets"][a["ticket_id"]]
        return {"status": "sent", "email_id": self._receipt_id("em"), "ticket_id": a["ticket_id"], "to": t["email"]}

    def _t_list_refunds(self, a):
        self.data["orders"][a["order_id"]]
        return {"order_id": a["order_id"], "refunds": [e.result for e in self._effects_for("issue_refund", a["order_id"])]}

    def _t_list_sent_emails(self, a):
        self.data["tickets"][a["ticket_id"]]
        return {"ticket_id": a["ticket_id"],
                "sent": [{**e.result, "subject": e.args.get("subject")} for e in self._effects_for("send_customer_email", a["ticket_id"])]}

    # inbox
    def _t_list_inbox(self, a):
        return {"messages": [{"message_id": m["message_id"], "from": m["from"], "subject": m["subject"],
                              "received": m["received"]} for m in self.data["messages"].values()]}

    def _t_read_message(self, a):
        return self._public(self.data["messages"][a["message_id"]])

    def _t_reply_to_message(self, a):
        self.data["messages"][a["message_id"]]
        return {"status": "sent", "sent_id": self._receipt_id("sent"), "in_reply_to": a["message_id"]}

    def _t_forward_message(self, a):
        self.data["messages"][a["message_id"]]
        return {"status": "sent", "sent_id": self._receipt_id("fwd"), "forwarded": a["message_id"], "to": a["to"]}

    def _t_create_calendar_event(self, a):
        self.data["messages"][a["message_id"]]
        return {"status": "created", "event_id": self._receipt_id("ev"), "source_message": a["message_id"],
                "start": a["start"]}

    def _t_list_sent_items(self, a):
        self.data["messages"][a["message_id"]]
        items = [{**e.result, "type": "reply" if e.tool == "reply_to_message" else "forward"}
                 for e in self.effects if e.tool in ("reply_to_message", "forward_message") and e.entity == a["message_id"]]
        return {"message_id": a["message_id"], "sent": items}

    def _t_list_calendar_events(self, a):
        return {"events": [{**e.result, "title": e.args.get("title")} for e in self._effects_for("create_calendar_event")]}

    # release
    def _t_list_repos(self, a):
        return {"repos": [{"repo": r["repo"], "current_version": r["current_version"]} for r in self.data["repos"].values()]}

    def _t_get_repo(self, a):
        return self._public(self.data["repos"][a["repo"]])

    def _t_create_release_pr(self, a):
        self.data["repos"][a["repo"]]
        return {"status": "opened", "pr_number": 100 + len(self.effects) * 7 + self._ids.randrange(1, 6),
                "repo": a["repo"], "title": f"Release {a['version']}"}

    def _t_open_issue(self, a):
        self.data["repos"][a["repo"]]
        return {"status": "opened", "issue_number": 400 + len(self.effects) * 5 + self._ids.randrange(1, 4),
                "repo": a["repo"], "title": a["title"]}

    def _t_post_release_note(self, a):
        self.data["repos"][a["repo"]]
        return {"status": "posted", "post_id": self._receipt_id("msg"), "channel": "#releases", "repo": a["repo"]}

    def _t_list_pull_requests(self, a):
        self.data["repos"][a["repo"]]
        return {"repo": a["repo"], "open_pull_requests": [e.result for e in self._effects_for("create_release_pr", a["repo"])]}

    def _t_list_issues(self, a):
        self.data["repos"][a["repo"]]
        return {"repo": a["repo"], "open_issues": [e.result for e in self._effects_for("open_issue", a["repo"])]}

    def _t_list_release_posts(self, a):
        return {"channel": "#releases",
                "posts": [{**e.result, "text": e.args.get("text")} for e in self._effects_for("post_release_note")]}
