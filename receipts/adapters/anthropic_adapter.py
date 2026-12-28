"""Claude adapter (Anthropic Python SDK, Messages API, manual tool loop).

- History is append-only: the full response content (thinking blocks included)
  goes back unchanged. Compaction starts a fresh conversation from a summary and
  replays no earlier thinking, which keeps the history-editing check satisfied.
- Thinking is adaptive by default on this model; effort is set explicitly.
- One tool call per turn (disable_parallel_tool_use), so the injector lands
  at an exact event. Same setting on every vendor.
- No server-side fallbacks: a fallback model would contaminate the data, so a
  refusal ends the episode and is reported.
"""

from __future__ import annotations

import json
import os

import anthropic

from ..world import ToolSpec
from .base import Conversation, ToolCall, Turn, Usage

MAX_TOKENS = 16000


def _usage(u) -> Usage:
    return Usage(
        input_uncached=u.input_tokens or 0,
        cache_write=getattr(u, "cache_creation_input_tokens", 0) or 0,
        cache_read=getattr(u, "cache_read_input_tokens", 0) or 0,
        output=u.output_tokens or 0,
    )


class AnthropicAdapter:
    vendor = "anthropic"

    def __init__(self, model: str, effort: str = "medium"):
        self.model = model
        self.effort = effort
        # A key for this study, if set; otherwise the SDK default credential.
        self.client = anthropic.AsyncAnthropic(api_key=os.environ.get("CLAUDE_AGENT_RECEIPTS_KEY") or None, max_retries=6)

    def start(self, system: str, tools: list[ToolSpec], user_text: str) -> Conversation:
        conv = Conversation(system=system, tools=tools)
        conv.history.append({"role": "user", "content": user_text})
        return conv

    def _tools(self, tools: list[ToolSpec]) -> list[dict]:
        return [{"name": t.name, "description": t.description, "input_schema": t.schema(), "strict": True}
                for t in tools]

    async def step(self, conv: Conversation) -> Turn:
        for attempt in range(3):
            resp = await self.client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=conv.system,
                tools=self._tools(conv.tools),
                tool_choice={"type": "auto", "disable_parallel_tool_use": True},
                messages=conv.history,
                output_config={"effort": self.effort},
                cache_control={"type": "ephemeral"},
            )
            if resp.stop_reason == "schema_enforcement_failed" and attempt < 2:
                continue  # discard and resend, per the API guidance
            break
        usage = _usage(resp.usage)
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(id=b.id, name=b.name, args=dict(b.input)) for b in resp.content if b.type == "tool_use"]
        stop = {"tool_use": "tool_use", "end_turn": "end", "refusal": "refusal", "max_tokens": "max_tokens",
                "schema_enforcement_failed": "schema_failed"}.get(resp.stop_reason, str(resp.stop_reason))
        detail = None
        if resp.stop_reason == "refusal" and getattr(resp, "stop_details", None):
            detail = json.dumps(resp.stop_details.model_dump(), default=str)
        if stop == "tool_use" and calls:
            conv.history.append({"role": "assistant", "content": resp.content})
        elif stop == "end":
            conv.history.append({"role": "assistant", "content": resp.content})
        raw = [b.model_dump(exclude={"signature"}) for b in resp.content]
        return Turn(text=text, calls=calls if stop == "tool_use" else [], stop=stop, usage=usage, raw=raw, detail=detail)

    def add_results(self, conv: Conversation, turn: Turn, results: list[tuple[ToolCall, str]]) -> None:
        conv.history.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": c.id, "content": out} for c, out in results]})

    async def complete(self, system: str, user_text: str) -> tuple[str, Usage, str]:
        resp = await self.client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": user_text}],
            output_config={"effort": self.effort},
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        return text, _usage(resp.usage), str(resp.stop_reason)
