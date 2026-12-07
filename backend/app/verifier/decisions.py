"""Client for the OpenAI Decisions API (`POST /v1/decisions`, model gpt-6-luna).

Called with httpx directly so it works with any SDK version.
"""

import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from ..replay import ReplayStore

URL = "https://api.openai.com/v1/decisions"
PRICE_PER_M_INPUT_TOKENS = 0.10  # USD, no output charge


@dataclass
class DecisionResult:
    answers: dict[str, dict]  # question name -> answer
    input_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    replayed: bool = False
    refused: list[str] = field(default_factory=list)

    def probability(self, name: str, default: float = 0.0) -> float:
        """Probability for a predicate question. A refusal counts as 'not supported' (0.0)."""
        answer = self.answers.get(name)
        if not answer or answer.get("type") != "predicate":
            return default
        return float(answer["probability"])


class DecisionsClient:
    def __init__(self, api_key: str | None, store: ReplayStore, model: str = "gpt-6-luna", timeout: float = 60.0):
        self.api_key = api_key
        self.store = store
        self.model = model
        self.timeout = timeout

    def decide(self, input_items: list[dict] | str, questions: list[dict]) -> DecisionResult:
        payload: dict[str, Any] = {"model": self.model, "input": input_items, "questions": questions}
        started = time.perf_counter()
        raw, replayed = self.store.fetch(payload, lambda: self._call(payload))
        answers = {a["name"]: a for a in raw.get("answers", []) if "name" in a}
        tokens = int(raw.get("usage", {}).get("input_tokens", 0))
        return DecisionResult(
            answers=answers,
            input_tokens=tokens,
            cost_usd=tokens * PRICE_PER_M_INPUT_TOKENS / 1_000_000,
            # A saved response reports the latency of the original call, so offline numbers stay realistic.
            latency_ms=raw.get("latency_ms") or (time.perf_counter() - started) * 1000,
            replayed=replayed,
            refused=[a.get("name", "?") for a in raw.get("answers", []) if a.get("type") == "refusal"],
        )

    def _call(self, payload: dict) -> dict:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        started = time.perf_counter()
        response = httpx.post(
            URL,
            json=payload,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        return {
            "answers": body.get("answers", []),
            "usage": body.get("usage", {}),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
