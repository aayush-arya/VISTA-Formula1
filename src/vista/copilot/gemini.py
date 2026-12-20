"""Gemini adapter for the copilot, written for a FREE-tier key (no billing account linked).

Written against Google's published docs for the Interactions API (`client.interactions.create`),
read on 2026-12-17. Parts the docs did not state (exception class names, the usage attribute path,
the shape of a user-input step) are handled defensively, and `scripts/gemini_smoke.py` checks the
real behaviour with three requests before a long run.

Free-tier facts that shape this code (from the project's own AI Studio rate-limit page, 2026-12-17,
`gemini-3.5-flash-lite`: 15 requests per minute, 500 per day):
- calls are spaced by a minimum interval, so the per-minute limit is not hit;
- a per-minute error is waited out and retried; a daily-quota error raises `QuotaExhaustedError`,
  which stops the run cleanly (finished answers are cached, see `evaluation/answer_cache.py`);
- the docs say this model ignores `temperature`, so answers are NOT deterministic. The answer
  cache is what makes a finished run reproducible: it replays the recorded answers.

Free-tier prompts and outputs are used by Google to improve its products. Only public lap data and
the synthetic demo rules are ever sent.

The key is read from the environment (`GEMINI_API_KEY`) by the SDK. It is never logged or stored.
"""
from __future__ import annotations

import importlib
import os
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.types import Message, ProviderResponse, ToolCall, ToolSpec

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_MIN_INTERVAL_S = 4.5  # 15 requests per minute is 4 s apart; keep a margin
RATE_WAIT_S = 35.0  # a per-minute limit clears within a minute
TRANSIENT_WAITS_S = (5.0, 15.0, 45.0)
FAILED_WAITS_S = (3.0, 8.0)  # an interaction that came back with status "failed"
RATE_ATTEMPTS = 4
MAX_OUTPUT_TOKENS = 2048


def _code(exc: BaseException) -> int | None:
    for attr in ("code", "status_code", "http_status"):
        try:
            return int(getattr(exc, attr))
        except (AttributeError, TypeError, ValueError):
            continue
    return None


def classify_error(exc: BaseException) -> str:
    """'daily' | 'rate' | 'transient' | 'fatal'. Based on codes and message text.

    The docs distinguish `quota_exceeded` (daily) from `rate_limit_exceeded` (per minute or
    per second), both HTTP 429. Python exception class names are not in the docs, so only the
    status code and the text are used. Misreading a per-minute limit as daily just stops the run
    early (it resumes from the cache); misreading the other way ends after a few retries.
    """
    text = f"{type(exc).__name__} {exc}".lower()
    code = _code(exc)
    if any(w in text for w in ("quota_exceeded", "per day", "perday", "daily")):
        return "daily"
    if code == 429 or any(w in text for w in (
        "rate_limit_exceeded", "resource_exhausted", "too_many_requests", " 429")
    ):
        return "rate"
    if code in (500, 502, 503, 504) or any(w in text for w in (
        "unavailable", "timed out", "timeout", "temporarily")
    ):
        return "transient"
    return "fatal"


def _plain(value: Any) -> Any:
    """Turn an SDK object into plain data for the ids and arguments we need."""
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return dump()
    return value


class Throttle:
    """Spaces calls by a minimum interval. One instance is shared by every provider that uses the
    same key, so concurrent chats from the API cannot exceed the per-minute limit together."""

    def __init__(
        self,
        min_interval_s: float = DEFAULT_MIN_INTERVAL_S,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.min_interval_s, self._sleep, self._clock = min_interval_s, sleep, clock
        self._last: float | None = None
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            if self._last is not None:
                wait = self.min_interval_s - (self._clock() - self._last)
                if wait > 0:
                    self._sleep(wait)
            self._last = self._clock()


class GeminiProvider:
    """Implements `LLMProvider` over the Interactions API with a manual tool loop.

    One instance holds the state of ONE conversation (the server-side interaction chain), so make
    one per question or chat. Share a `Throttle` between instances that use the same key.
    """

    is_mock = False

    def __init__(
        self,
        client: Any,
        model: str = DEFAULT_MODEL,
        *,
        min_interval_s: float = DEFAULT_MIN_INTERVAL_S,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        secrets: Sequence[str] = (),
        throttle: Throttle | None = None,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> None:
        self.client = client
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.name = f"gemini:{model}"
        self.min_interval_s = min_interval_s
        self._sleep = sleep
        self._throttle = throttle or Throttle(min_interval_s, sleep, clock)
        self._secrets = [s for s in secrets if s]
        self._conv: tuple[str, str] | None = None  # (system, first user) of the live conversation
        self._synced = 0  # messages already known to the server, incl. its own reply
        self._last_id: str | None = None
        self.requests = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.last_raw = ""  # repr of the latest response, for the smoke test and debugging

    # --- conversation mapping -------------------------------------------------------------

    def _build_input(self, messages: Sequence[Message]) -> tuple[Any, str | None, str]:
        system = next((m.content for m in messages if m.role == "system"), "")
        first_user = next((m.content for m in messages if m.role == "user"), "")
        conv = (system, first_user)
        if conv != self._conv or len(messages) < self._synced or self._last_id is None:
            self._conv = conv
            return first_user, None, system  # a new conversation starts from the question
        pending = list(messages[self._synced:])
        tools = [m for m in pending if m.role == "tool"]
        users = [m for m in pending if m.role == "user"]
        if tools and not users:
            items = [{
                "type": "function_result",
                "name": m.name or "",
                "call_id": m.tool_call_id or "",
                "result": [{"type": "text", "text": m.content}],
            } for m in tools]
            return items, self._last_id, system
        if users and not tools:
            return users[-1].content, self._last_id, system  # a guardrail repair request
        raise ProviderError(
            "unsupported message sequence for the Gemini adapter (tool results and a user "
            "message pending together)"
        )

    @staticmethod
    def _declarations(tools: Sequence[ToolSpec]) -> list[dict[str, Any]]:
        return [{"type": "function", "name": t.name, "description": t.description,
                 "parameters": t.parameters} for t in tools]

    # --- calling --------------------------------------------------------------------------

    def _redact(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text

    def _create(self, **kwargs: Any) -> Any:
        rate_tries = transient_tries = failed_tries = 0
        while True:
            self._throttle.wait()
            try:
                interaction = self.client.interactions.create(**kwargs)
            except Exception as exc:  # the SDK's exception classes are not in the docs
                kind = classify_error(exc)
                detail = self._redact(f"{type(exc).__name__}: {exc}")[:600]
                if kind == "daily":
                    raise QuotaExhaustedError(f"daily quota reached ({detail})") from None
                if kind == "rate" and rate_tries < RATE_ATTEMPTS - 1:
                    rate_tries += 1
                    self._sleep(RATE_WAIT_S)
                    continue
                if kind == "transient" and transient_tries < len(TRANSIENT_WAITS_S):
                    self._sleep(TRANSIENT_WAITS_S[transient_tries])
                    transient_tries += 1
                    continue
                raise ProviderError(f"{kind} error from the API: {detail}") from None
            self.requests += 1
            if getattr(interaction, "status", None) == "failed":
                # The API can answer HTTP 200 with status "failed" and no text (seen with code
                # malformed_tool_call). It must never become an empty answer.
                self.last_raw = repr(interaction)[:4000]
                if failed_tries < len(FAILED_WAITS_S):
                    self._sleep(FAILED_WAITS_S[failed_tries])
                    failed_tries += 1
                    continue
                errors = getattr(interaction, "errors", None) or []
                detail = self._redact("; ".join(
                    f"{getattr(e, 'code', '?')}: {getattr(e, 'message', e)}" for e in errors
                ) or "no error detail")[:600]
                raise ProviderError(f"the interaction failed: {detail}")
            return interaction

    def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ProviderResponse:
        payload, previous_id, system = self._build_input(messages)
        kwargs: dict[str, Any] = {
            "model": self.model,
            "input": payload,
            "generation_config": {"max_output_tokens": self.max_output_tokens},
        }
        if system:
            kwargs["system_instruction"] = system
        if tools:
            kwargs["tools"] = self._declarations(tools)  # declarations are not stored server-side
        if previous_id:
            kwargs["previous_interaction_id"] = previous_id
        interaction = self._create(**kwargs)
        self.last_raw = repr(interaction)[:4000]

        self._last_id = getattr(interaction, "id", None)
        self._synced = len(messages) + 1  # the agent appends the model's reply as one message
        usage = getattr(interaction, "usage", None)
        self.input_tokens += int(getattr(usage, "total_input_tokens", 0) or 0)
        self.output_tokens += int(getattr(usage, "total_output_tokens", 0) or 0)

        calls: list[ToolCall] = []
        for step in getattr(interaction, "steps", None) or []:
            if getattr(step, "type", None) == "function_call":
                args = _plain(getattr(step, "arguments", None)) or {}
                calls.append(ToolCall(
                    id=str(getattr(step, "id", "")),
                    name=str(getattr(step, "name", "")),
                    arguments=dict(args),
                ))
        text = getattr(interaction, "output_text", None) or ""
        if not text.strip() and not calls:
            raise ProviderError(
                f"empty reply (status {getattr(interaction, 'status', None)!r}, no text and no tool call)"
            )
        return ProviderResponse(content=text, tool_calls=tuple(calls))


def _settings_from_env() -> tuple[str, Any, str, float]:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise ProviderError(
            "GEMINI_API_KEY is not set. In your own PowerShell window run: "
            '$env:GEMINI_API_KEY = Read-Host "Paste key"'
        )
    try:
        genai = importlib.import_module("google.genai")
    except ImportError as exc:
        raise ProviderError(
            "the Google SDK is not installed. Run: uv sync --extra fastf1 --extra api --extra gemini"
        ) from exc
    return (
        key,
        genai.Client(),
        os.environ.get("VISTA_GEMINI_MODEL", DEFAULT_MODEL),
        float(os.environ.get("VISTA_GEMINI_MIN_INTERVAL_S", DEFAULT_MIN_INTERVAL_S)),
    )


def build_gemini_provider() -> GeminiProvider:
    """Factory for `--provider vista.copilot.gemini:build_gemini_provider` (one conversation).

    Environment: GEMINI_API_KEY (required, read by the SDK), VISTA_GEMINI_MODEL (default
    gemini-3.5-flash-lite), VISTA_GEMINI_MIN_INTERVAL_S (default 4.5).
    """
    key, client, model, interval = _settings_from_env()
    return GeminiProvider(client, model, min_interval_s=interval, secrets=[key])


def build_gemini_factory() -> Callable[[], GeminiProvider]:
    """For a server: returns a function that makes a fresh provider per chat. All of them share one
    client and one throttle, so the free per-minute limit holds across concurrent chats."""
    key, client, model, interval = _settings_from_env()
    throttle = Throttle(interval)
    return lambda: GeminiProvider(client, model, throttle=throttle, secrets=[key])
