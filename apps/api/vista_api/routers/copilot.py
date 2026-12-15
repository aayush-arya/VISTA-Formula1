"""POST /copilot/chat: a server-sent-events stream of the copilot's steps."""
from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from vista.copilot.agent import ChatContext, CopilotAgent, Event
from vista.copilot.mock import RuleBasedMockProvider
from vista.copilot.tools import ToolRegistry
from vista_api.deps import get_copilot_tools
from vista_api.schemas import ChatEvent, ChatRequest

router = APIRouter(prefix="/copilot", tags=["copilot"])

DESCRIPTION = (
    "Streams server-sent events. Each event has an SSE `event:` name equal to its `type` "
    "(token, tool_call, tool_result, citation, done) and a JSON `data:` line shaped like the "
    "ChatEvent schema. A run always ends with exactly one `done` event. With the 'mock' provider "
    "the answer is assembled from tool results by rules; it is not written by a language model."
)


def _sse(event: Event) -> str:
    payload = asdict(event)
    return f"event: {payload['type']}\ndata: {json.dumps(payload)}\n\n"


@router.post(
    "/chat",
    response_class=StreamingResponse,
    responses={200: {"description": DESCRIPTION, "model": ChatEvent}},
    summary="Ask the copilot (server-sent events)",
)
def chat(
    body: ChatRequest, tools: Annotated[ToolRegistry, Depends(get_copilot_tools)]
) -> StreamingResponse:
    agent = CopilotAgent(RuleBasedMockProvider(), tools)
    context = ChatContext(body.race_id, body.lap, body.driver)

    def stream() -> Iterator[str]:
        for event in agent.stream(body.question, context):
            yield _sse(event)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
