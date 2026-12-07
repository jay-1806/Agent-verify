"""Text embeddings (OpenAI text-embedding-3-small) with saved-response replay."""

import time

import httpx

from ..replay import ReplayStore

URL = "https://api.openai.com/v1/embeddings"
MODEL = "text-embedding-3-small"
PRICE_PER_M_TOKENS = 0.02  # USD


class Embedder:
    def __init__(self, api_key: str | None, store: ReplayStore, model: str = MODEL):
        self.api_key = api_key
        self.store = store
        self.model = model
        self.last_ms = 0.0  # time the last embedding took (the original call's time when replayed)

    def embed(self, text: str) -> list[float]:
        payload = {"model": self.model, "input": text}
        raw, _ = self.store.fetch(payload, lambda: self._call(payload))
        self.last_ms = raw.get("latency_ms", 0.0)
        return raw["embedding"]

    def _call(self, payload: dict) -> dict:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        started = time.perf_counter()
        r = httpx.post(URL, json=payload, headers={"Authorization": f"Bearer {self.api_key}"}, timeout=60)
        r.raise_for_status()
        return {"embedding": r.json()["data"][0]["embedding"], "latency_ms": round((time.perf_counter() - started) * 1000, 1)}
