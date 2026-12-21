import asyncio
import json
from typing import Any

import anthropic.types
import httpx2
import openai.types.chat

from fde_kit.providers import (
    AnthropicAdapter,
    LLMResult,
    OpenAIAdapter,
    ToolCall,
    _to_anthropic_tool_choice,
    _to_anthropic_tools,
)
from fde_kit.settings import Settings


def _anthropic_payload(
    *,
    text: str = "",
    tool_calls: list[dict[str, Any]] | None = None,
    stop_reason: str = "end_turn",
    model: str = "test-model",
    input_tokens: int = 42,
    output_tokens: int = 18,
) -> dict[str, Any]:
    content: list[dict[str, Any]] = []
    if text:
        content.append({"type": "text", "text": text})
    for tc in tool_calls or []:
        content.append(
            {
                "type": "tool_use",
                "id": tc["id"],
                "name": tc["name"],
                "input": tc["input"],
            }
        )
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": stop_reason,
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }


def _openai_payload(
    *,
    text: str | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    finish_reason: str = "stop",
    model: str = "test-model",
    prompt_tokens: int = 42,
    completion_tokens: int = 18,
) -> dict[str, Any]:
    msg: dict[str, Any] = {"role": "assistant", "content": text}
    if tool_calls:
        msg["tool_calls"] = [
            {
                "id": tc["id"],
                "type": "function",
                "function": {"name": tc["name"], "arguments": json.dumps(tc["input"])},
            }
            for tc in tool_calls
        ]
    return {
        "id": "chatcmpl_1",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish_reason}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def test_both_adapters_return_identical_llm_result_shape(settings: Settings) -> None:
    tool_calls = [{"id": "call_1", "name": "get_weather", "input": {"city": "Boston"}}]
    anth_transport = httpx2.MockTransport(
        lambda req: httpx2.Response(
            200,
            headers={"request-id": "req_shared"},
            json=_anthropic_payload(tool_calls=tool_calls, stop_reason="tool_use"),
        )
    )
    oa_transport = httpx2.MockTransport(
        lambda req: httpx2.Response(
            200,
            headers={"x-request-id": "req_shared"},
            json=_openai_payload(tool_calls=tool_calls, finish_reason="tool_calls"),
        )
    )

    anth_res = asyncio.run(
        AnthropicAdapter(settings, transport=anth_transport).complete(
            [{"role": "user", "content": "weather?"}], model="test-model"
        )
    )
    oa_res = asyncio.run(
        OpenAIAdapter(settings, transport=oa_transport).complete(
            [{"role": "user", "content": "weather?"}], model="test-model"
        )
    )

    assert isinstance(anth_res, LLMResult)
    assert isinstance(oa_res, LLMResult)
    assert anth_res.model_dump(exclude={"raw"}) == oa_res.model_dump(exclude={"raw"})
    assert anth_res.text == ""
    assert anth_res.stop_reason == "tool_use"
    assert anth_res.tool_calls == [
        ToolCall(id="call_1", name="get_weather", input={"city": "Boston"})
    ]
    assert isinstance(anth_res.raw, anthropic.types.Message)
    assert isinstance(oa_res.raw, openai.types.chat.ChatCompletion)


def test_messages_passthrough_and_openai_to_anthropic_translation(
    settings: Settings,
) -> None:
    captured: list[dict[str, Any]] = []
    multimodal = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "describe"},
                {"type": "image", "source": {"type": "base64", "data": "abc"}},
            ],
        }
    ]
    openai_tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Weather lookup",
                "parameters": {
                    "type": "object",
                    "properties": {"city": {"type": "string"}},
                },
            },
        }
    ]
    openai_choice = {"type": "function", "function": {"name": "get_weather"}}

    def anth_handler(req: httpx2.Request) -> httpx2.Response:
        captured.append(json.loads(req.content))
        return httpx2.Response(200, json=_anthropic_payload(text="ok"))

    def oa_handler(req: httpx2.Request) -> httpx2.Response:
        captured.append(json.loads(req.content))
        return httpx2.Response(200, json=_openai_payload(text="ok"))

    asyncio.run(
        AnthropicAdapter(
            settings, transport=httpx2.MockTransport(anth_handler)
        ).complete(
            multimodal,
            model="claude-sonnet-4-6",
            system="Be brief.",
            tools=openai_tools,
            tool_choice=openai_choice,
        )
    )
    asyncio.run(
        OpenAIAdapter(settings, transport=httpx2.MockTransport(oa_handler)).complete(
            multimodal,
            model="gpt-4o",
            system="Be brief.",
            tools=openai_tools,
            tool_choice=openai_choice,
        )
    )

    assert captured[0]["messages"] == multimodal
    assert captured[0]["system"] == "Be brief."
    assert captured[0]["temperature"] == 0.0
    assert captured[0]["tools"] == [
        {
            "name": "get_weather",
            "description": "Weather lookup",
            "input_schema": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
            },
        }
    ]
    assert captured[0]["tool_choice"] == {"type": "tool", "name": "get_weather"}

    assert len(multimodal) == 1
    assert captured[1]["messages"] == [
        {"role": "system", "content": "Be brief."},
        *multimodal,
    ]
    assert captured[1]["tools"] == openai_tools
    assert captured[1]["tool_choice"] == openai_choice
    assert _to_anthropic_tool_choice("auto") == {"type": "auto"}
    assert _to_anthropic_tool_choice("required") == {"type": "any"}
    assert _to_anthropic_tool_choice("none") == {"type": "none"}
    anth_tool = [{"name": "x", "input_schema": {"type": "object"}}]
    assert _to_anthropic_tools(anth_tool) == anth_tool
