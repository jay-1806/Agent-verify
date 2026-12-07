"""Saved API responses, so the demo and the tests work without internet or a key.

Every request is hashed. If the hash is in the saved file, we reuse the answer.
Otherwise (mode "auto" with a key) we call OpenAI and save the answer.
"""

import hashlib
import json
import threading
from pathlib import Path
from typing import Any, Callable


class ReplayMiss(RuntimeError):
    """No saved response for this request and live calls are not allowed."""


def request_key(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


class ReplayStore:
    def __init__(self, path: Path, mode: str = "auto", can_call_live: bool = True):
        self.path = Path(path)
        self.mode = mode
        self.can_call_live = can_call_live
        self._lock = threading.Lock()
        self._data: dict[str, Any] = json.loads(self.path.read_text()) if self.path.exists() else {}

    def fetch(self, payload: Any, call_live: Callable[[], Any]) -> tuple[Any, bool]:
        """Returns (response, replayed)."""
        key = request_key(payload)
        if self.mode != "live" and key in self._data:
            return self._data[key], True
        if self.mode == "replay" or not self.can_call_live:
            raise ReplayMiss(f"No saved response in {self.path.name} (key {key[:10]}) and live calls are off.")
        response = call_live()
        with self._lock:
            self._data[key] = response
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, indent=1, sort_keys=True) + "\n")
        return response, False
