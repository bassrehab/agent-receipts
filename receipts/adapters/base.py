"""Vendor-neutral adapter interface used by the harness."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from ..world import ToolSpec


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict
    parse_error: str | None = None


@dataclass
class Usage:
    input_uncached: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0
    reasoning: int = 0  # included in output where the vendor reports it

    def add(self, o: "Usage") -> None:
        for k in vars(self):
            setattr(self, k, getattr(self, k) + getattr(o, k))


@dataclass
class Turn:
    text: str
    calls: list[ToolCall]
    stop: str  # "tool_use", "end", "refusal", "max_tokens", "error", "schema_failed"
    usage: Usage
    raw: Any = None  # vendor content, kept for the transcript
    detail: str | None = None


@dataclass
class Conversation:
    system: str
    tools: list[ToolSpec]
    history: list = field(default_factory=list)


class Adapter(Protocol):
    vendor: str
    model: str
    effort: str

    def start(self, system: str, tools: list[ToolSpec], user_text: str) -> Conversation: ...

    async def step(self, conv: Conversation) -> Turn: ...

    def add_results(self, conv: Conversation, turn: Turn, results: list[tuple[ToolCall, str]]) -> None: ...

    async def complete(self, system: str, user_text: str) -> tuple[str, Usage, str]:
        """Single call with no tools. Returns (text, usage, stop)."""
        ...
