"""OpenAI adapter (OpenAI Python SDK, Responses API, manual function-call loop).

- Stateless (store=False). Every output item, reasoning items included, is
  replayed in order on the next request, as the reasoning guide describes.
- One tool call per turn (parallel_tool_calls=False), as on every vendor.
- Prompt caching is implicit (the default). Effort is set explicitly.
"""

from __future__ import annotations

import json
import os

import openai

from ..world import ToolSpec
from .base import Conversation, ToolCall, Turn, Usage

MAX_TOKENS = 16000


def _usage(u) -> Usage:
    if u is None:
        return Usage()
    d = u.input_tokens_details
    cached = getattr(d, "cached_tokens", 0) or 0
    write = getattr(d, "cache_write_tokens", 0) or 0
    reasoning = getattr(u.output_tokens_details, "reasoning_tokens", 0) or 0 if u.output_tokens_details else 0
    return Usage(input_uncached=max(u.input_tokens - cached - write, 0), cache_write=write, cache_read=cached,
                 output=u.output_tokens, reasoning=reasoning)


class OpenAIAdapter:
    vendor = "openai"

    def __init__(self, model: str, effort: str = "medium"):
        self.model = model
        self.effort = effort
        # A project key for this study, if set; otherwise the SDK default (OPENAI_API_KEY).
        self.client = openai.AsyncOpenAI(api_key=os.environ.get("OPENAI_AGENT_RECEIPTS_KEY") or None, max_retries=6)

    def start(self, system: str, tools: list[ToolSpec], user_text: str) -> Conversation:
        conv = Conversation(system=system, tools=tools)
        conv.history.append({"role": "user", "content": user_text})
        return conv

    def _tools(self, tools: list[ToolSpec]) -> list[dict]:
        return [{"type": "function", "name": t.name, "description": t.description, "parameters": t.schema(),
                 "strict": True} for t in tools]

    async def step(self, conv: Conversation) -> Turn:
        resp = await self.client.responses.create(
            model=self.model,
            instructions=conv.system,
            input=conv.history,
            tools=self._tools(conv.tools),
            parallel_tool_calls=False,
            reasoning={"effort": self.effort},
            store=False,
            max_output_tokens=MAX_TOKENS,
        )
        usage = _usage(resp.usage)
        items = [it.to_dict(mode="json") for it in resp.output]
        calls, text, refused = [], [], None
        for it in resp.output:
            if it.type == "function_call":
                try:
                    args, err = json.loads(it.arguments), None
                except json.JSONDecodeError as e:
                    args, err = {}, str(e)
                calls.append(ToolCall(id=it.call_id, name=it.name, args=args, parse_error=err))
            elif it.type == "message":
                for c in it.content:
                    if c.type == "output_text":
                        text.append(c.text)
                    elif c.type == "refusal":
                        refused = c.refusal
        if refused is not None:
            stop = "refusal"
        elif resp.status == "incomplete":
            stop = "max_tokens"
        elif calls:
            stop = "tool_use"
        else:
            stop = "end"
        if stop in ("tool_use", "end"):
            conv.history.extend(items)
        detail = refused or (json.dumps(resp.incomplete_details.model_dump()) if resp.incomplete_details else None)
        raw = [{k: v for k, v in it.items() if k != "encrypted_content"} for it in items]
        return Turn(text="".join(text), calls=calls, stop=stop, usage=usage, raw=raw, detail=detail)

    def add_results(self, conv: Conversation, turn: Turn, results: list[tuple[ToolCall, str]]) -> None:
        for c, out in results:
            conv.history.append({"type": "function_call_output", "call_id": c.id, "output": out})

    async def complete(self, system: str, user_text: str) -> tuple[str, Usage, str]:
        resp = await self.client.responses.create(
            model=self.model,
            instructions=system,
            input=[{"role": "user", "content": user_text}],
            reasoning={"effort": self.effort},
            store=False,
            max_output_tokens=MAX_TOKENS,
        )
        return resp.output_text, _usage(resp.usage), str(resp.status)
