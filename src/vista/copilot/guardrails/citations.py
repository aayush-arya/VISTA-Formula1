"""Citation check: every [rule:ID] in an answer must be a chunk that a tool actually retrieved."""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from vista.copilot.guardrails.result import Violation

CITATION = re.compile(r"\[rule:([^\]]+)\]")


def extract_citations(text: str) -> list[str]:
    return CITATION.findall(text)


def retrieved_ids(tool_results: Iterable[dict[str, Any]]) -> set[str]:
    """Chunk ids returned by search_rules calls during this run."""
    ids: set[str] = set()
    for result in tool_results:
        for chunk in result.get("chunks", []) if isinstance(result, dict) else []:
            if isinstance(chunk, dict) and isinstance(chunk.get("id"), str):
                ids.add(chunk["id"])
    return ids


def check_citations(answer: str, retrieved: set[str]) -> list[Violation]:
    return [
        Violation("citation", cid, f"{cid} was not retrieved by any tool in this run")
        for cid in dict.fromkeys(extract_citations(answer))
        if cid not in retrieved
    ]
