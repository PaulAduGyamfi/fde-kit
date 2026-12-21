from __future__ import annotations

import json
from typing import Any

import anthropic
import httpx2
import openai
from pydantic import BaseModel, Field

from fde_kit.settings import Settings

_OPENAI_STOP_REASONS = {
    "stop": "end_turn",
    "tool_calls": "tool_use",
    "length": "max_tokens",
}


class ToolCall(BaseModel):
    id: str
    name: str
    input: dict[str, Any]


class LLMResult(BaseModel):
    text: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    stop_reason: str | None = None
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float | None = None
    request_id: str | None = None
    raw: Any = None


def _to_anthropic_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for tool in tools:
        if tool.get("type") == "function":
            fn = tool.get("function", tool)
            item: dict[str, Any] = {
                "name": fn["name"],
                "input_schema": fn.get(
                    "parameters", {"type": "object", "properties": {}}
                ),
            }
            if "description" in fn:
                item["description"] = fn["description"]
            converted.append(item)
        else:
            converted.append(tool)
    return converted


def _to_anthropic_tool_choice(tool_choice: Any) -> Any:
    if tool_choice == "auto":
        return {"type": "auto"}
    if tool_choice == "required":
        return {"type": "any"}
    if tool_choice == "none":
        return {"type": "none"}
    if isinstance(tool_choice, dict) and tool_choice.get("type") == "function":
        fn = tool_choice.get("function", tool_choice)
        return {"type": "tool", "name": fn["name"]}
    return tool_choice


def _http_client(
    settings: Settings, transport: httpx2.AsyncBaseTransport | None
) -> httpx2.AsyncClient:
    timeout = httpx2.Timeout(connect=5.0, read=settings.timeout_s, write=10.0, pool=5.0)
    return httpx2.AsyncClient(timeout=timeout, transport=transport)


class AnthropicAdapter:
    def __init__(
        self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        self._transport = transport

    async def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
    ) -> LLMResult:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "extra_body": {"temperature": temperature},
        }
        if system is not None:
            kwargs["system"] = system
        if tools is not None:
            kwargs["tools"] = _to_anthropic_tools(tools)
        if tool_choice is not None:
            kwargs["tool_choice"] = _to_anthropic_tool_choice(tool_choice)

        async with _http_client(self._settings, self._transport) as hc:
            client = anthropic.AsyncAnthropic(
                api_key=self._settings.anthropic_api_key,
                http_client=hc,
                max_retries=0,
            )
            resp = await client.messages.create(**kwargs)

        return LLMResult(
            text="".join(b.text for b in resp.content if b.type == "text"),
            tool_calls=[
                ToolCall(id=b.id, name=b.name, input=dict(b.input))
                for b in resp.content
                if b.type == "tool_use"
            ],
            stop_reason=resp.stop_reason,
            model=resp.model,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            latency_ms=0.0,
            request_id=getattr(resp, "_request_id", None) or getattr(resp, "id", None),
            raw=resp,
        )


class OpenAIAdapter:
    def __init__(
        self, settings: Settings, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        self._settings = settings
        self._transport = transport

    async def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
    ) -> LLMResult:
        payload = (
            [{"role": "system", "content": system}, *messages]
            if system is not None
            else messages
        )
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": payload,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools is not None:
            kwargs["tools"] = tools
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice

        async with _http_client(self._settings, self._transport) as hc:
            client = openai.AsyncOpenAI(
                api_key=self._settings.openai_api_key,
                base_url=self._settings.openai_base_url,
                http_client=hc,
                max_retries=0,
            )
            resp = await client.chat.completions.create(**kwargs)

        choice = resp.choices[0]
        msg = choice.message
        finish = choice.finish_reason
        usage = resp.usage
        return LLMResult(
            text=msg.content or "",
            tool_calls=[
                ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    input=json.loads(tc.function.arguments or "{}"),
                )
                for tc in (msg.tool_calls or [])
            ],
            stop_reason=_OPENAI_STOP_REASONS.get(finish, finish) if finish else None,
            model=resp.model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=0.0,
            request_id=getattr(resp, "_request_id", None) or getattr(resp, "id", None),
            raw=resp,
        )


ADAPTERS: dict[str, type[AnthropicAdapter | OpenAIAdapter]] = {
    "anthropic": AnthropicAdapter,
    "openai": OpenAIAdapter,
}
