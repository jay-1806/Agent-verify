"""Text embeddings (OpenAI text-embedding-3-small) with saved-response replay."""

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

    def embed(self, text: str) -> list[float]:
        payload = {"model": self.model, "input": text}
        raw, _ = self.store.fetch(payload, lambda: self._call(payload))
        return raw["embedding"]

    def _call(self, payload: dict) -> dict:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        r = httpx.post(URL, json=payload, headers={"Authorization": f"Bearer {self.api_key}"}, timeout=60)
        r.raise_for_status()
        return {"embedding": r.json()["data"][0]["embedding"]}
