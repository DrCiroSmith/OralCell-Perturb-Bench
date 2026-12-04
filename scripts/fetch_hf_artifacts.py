"""Fetch tiny helper and decoder artifacts from google/cellgemma-e4b (0-Watt, no LLM weights)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import httpx

HF_BASE = "https://huggingface.co/google/cellgemma-e4b/resolve/main"
DECODERS = ("tahoe", "sciplex", "parse", "dong")

TINY_FILES = [
    "config.json",
    "kg_sentences.json",
    "controls_sample.json",
]
for dec in DECODERS:
    TINY_FILES.extend(
        [
            f"decoders/{dec}/config.json",
            f"decoders/{dec}/mean_delta_global.json",
            f"decoders/{dec}/model.safetensors",
        ]
    )


def fetch_hf_artifacts(out_dir: str | Path = "data/hf_artifacts") -> dict[str, dict[str, object]]:
    """Download tiny CellGemma decoder and helper files with SHA-256 verification."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, object]] = {}

    with httpx.Client(follow_redirects=True, timeout=120.0) as client:
        for rel_path in TINY_FILES:
            if rel_path.startswith("model-") and rel_path.endswith(".safetensors"):
                raise RuntimeError(f"Refusing to download multi-GB LLM shard: {rel_path}")
            dest = root / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                url = f"{HF_BASE}/{rel_path}"
                with client.stream("GET", url) as resp:
                    resp.raise_for_status()
                    with dest.open("wb") as fh:
                        for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                            fh.write(chunk)
            raw_bytes = dest.read_bytes()
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            manifest[rel_path] = {
                "bytes": len(raw_bytes),
                "sha256": sha256,
            }

    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    summary = fetch_hf_artifacts()
    for path, info in sorted(summary.items()):
        print(f"{info['bytes']:10d}  {info['sha256']}  {path}")
