"""Shared HTTP client for public JSON APIs: disk cache, minimum interval, hourly budget, retries.

Sources subclass or wrap this so that throttling and caching behave the same everywhere and tests
can run against `httpx.MockTransport` with a fake clock (no network).
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

RETRY_STATUSES = (429, 500, 502, 503, 504)


class HttpSourceError(RuntimeError):
    pass


class CachedJsonClient:
    def __init__(
        self,
        base_url: str,
        cache_dir: Path | str,
        min_interval_s: float = 1.0,
        hourly_budget: int | None = None,
        max_retries: int = 5,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.min_interval_s = min_interval_s
        self.hourly_budget = hourly_budget
        self.max_retries = max_retries
        self._client = client or httpx.Client(base_url=base_url, timeout=60.0)
        self._sleep = sleep
        self._clock = clock
        self._last_request = -1e9
        self._sent: deque[float] = deque()

    def _cache_path(self, path: str, params: dict[str, Any]) -> Path:
        name = path.strip("/")  # same key format as the original OpenF1 cache: files stay valid
        key = json.dumps([name, sorted(params.items())], default=str)
        digest = hashlib.sha256(key.encode()).hexdigest()[:16]
        safe = name.replace("/", "_") or "root"
        return self.cache_dir / f"{safe}_{digest}.json"

    def _throttle(self) -> None:
        wait = self.min_interval_s - (self._clock() - self._last_request)
        if wait > 0:
            self._sleep(wait)
        if self.hourly_budget is not None:
            now = self._clock()
            while self._sent and now - self._sent[0] >= 3600.0:
                self._sent.popleft()
            if len(self._sent) >= self.hourly_budget:
                self._sleep(3600.0 - (now - self._sent[0]))
        self._last_request = self._clock()
        self._sent.append(self._last_request)

    def is_empty_result(self, resp: httpx.Response) -> bool:
        """Hook: return True if a non-200 response means 'no rows' for this API."""
        return False

    def get_json(self, path: str, **params: Any) -> Any:
        cached = self._cache_path(path, params)
        if cached.exists():
            return json.loads(cached.read_text(encoding="utf-8"))
        for attempt in range(self.max_retries + 1):
            self._throttle()
            resp = self._client.get(path, params=params)
            if resp.status_code == 200:
                data = resp.json()
                self._store(cached, data)
                return data
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After")
                self._sleep(float(retry_after) if retry_after else min(2.0**attempt, 30.0))
                continue
            if self.is_empty_result(resp):
                self._store(cached, [])
                return []
            raise HttpSourceError(f"{path} {params}: HTTP {resp.status_code}")
        raise HttpSourceError(f"{path} {params}: retries exhausted")

    def _store(self, path: Path, data: Any) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
