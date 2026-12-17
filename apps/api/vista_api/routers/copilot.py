"""POST /copilot/chat: a server-sent-events stream of the copilot's steps."""
from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from vista.copilot.agent import ChatContext, CopilotAgent, Event
from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.tools import ToolRegistry
from vista_api.deps import get_copilot_tools, get_provider_choice, get_settings, provider_status
from vista_api.providers import ProviderChoice
from vista_api.schemas import ChatEvent, ChatRequest, CopilotInfo, ErrorEventOut
from vista_api.settings import Settings

router = APIRouter(prefix="/copilot", tags=["copilot"])

DESCRIPTION = (
    "Streams server-sent events. Each event has an SSE `event:` name equal to its `type` "
    "(token, tool_call, tool_result, citation, done, error) and a JSON `data:` line shaped like the "
    "ChatEvent schema. A run ends with exactly one `done` event, or with one `error` event if the "
    "language-model provider failed. With the 'mock' provider the answer is assembled from tool "
    "results by rules; it is not written by a language model. The provider is chosen on the "
    "server (GET /copilot/info), never by the request."
)


def _sse(event: Event) -> str:
    payload = asdict(event)
    return f"event: {payload['type']}\ndata: {json.dumps(payload)}\n\n"


def _sse_error(kind: Literal["quota", "provider"], message: str) -> str:
    payload = ErrorEventOut(kind=kind, message=message).model_dump()
    return f"event: error\ndata: {json.dumps(payload)}\n\n"


@router.get("/info", response_model=CopilotInfo, summary="Which provider answers chats")
def info(settings: Annotated[Settings, Depends(get_settings)]) -> CopilotInfo:
    choice, detail = provider_status(settings)
    if choice is None:
        return CopilotInfo(
            provider="gemini" if settings.copilot_provider == "gemini" else "mock",
            model=None, is_mock=False, available=False, detail=detail,
            sends_prompts_off_device=True,
        )
    return CopilotInfo(
        provider=choice.name,
        model=choice.model, is_mock=choice.is_mock, available=True, detail=None,
        sends_prompts_off_device=choice.sends_prompts_off_device,
    )


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={200: {"description": DESCRIPTION, "model": ChatEvent}},
    summary="Ask the copilot (server-sent events)",
)
def chat(
    body: ChatRequest,
    tools: Annotated[ToolRegistry, Depends(get_copilot_tools)],
    choice: Annotated[ProviderChoice, Depends(get_provider_choice)],
) -> StreamingResponse:
    agent = CopilotAgent(choice.make(), tools)
    context = ChatContext(body.race_id, body.lap, body.driver)

    def stream() -> Iterator[str]:
        try:
            for event in agent.stream(body.question, context):
                yield _sse(event)
        except QuotaExhaustedError as exc:
            yield _sse_error("quota", str(exc))
        except ProviderError as exc:
            yield _sse_error("provider", str(exc))

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
