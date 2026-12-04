"""Deterministic SHA-256 disk cache for remote Stage 1 API responses."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


def compute_prompt_hash(
    model_id: str,
    raw_prompt: str,
    generation_params: Mapping[str, Any] | None = None,
) -> str:
    """Compute a deterministic SHA-256 hex digest over model_id, prompt, and generation params."""
    canonical_payload = {
        "model_id": model_id,
        "prompt": raw_prompt,
        "generation": dict(generation_params or {}),
    }
    encoded = json.dumps(
        canonical_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class DiskResponseCache:
    """Simple JSON-per-hash disk cache so identical API prompts never pay twice."""

    def __init__(self, cache_dir: str | Path) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def path_for(self, prompt_sha256: str) -> Path:
        return self.cache_dir / f"{prompt_sha256}.json"

    def get(self, prompt_sha256: str) -> dict[str, Any] | None:
        target = self.path_for(prompt_sha256)
        if not target.exists():
            return None
        return json.loads(target.read_text(encoding="utf-8"))

    def set(
        self,
        prompt_sha256: str,
        model_id: str,
        raw_prompt: str,
        response_payload: Mapping[str, Any],
    ) -> Path:
        target = self.path_for(prompt_sha256)
        record = {
            "prompt_sha256": prompt_sha256,
            "model_id": model_id,
            "cached_at_utc": datetime.now(timezone.utc).isoformat(),
            "prompt_length": len(raw_prompt),
            "response": dict(response_payload),
        }
        target.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
        return target
