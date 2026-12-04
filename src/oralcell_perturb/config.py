"""Configuration loader for configs/models.yaml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml


@dataclass(frozen=True)
class CacheConfig:
    directory: Path
    enabled: bool = True


@dataclass(frozen=True)
class ModelEntry:
    name: str
    kind: str
    description: str
    enabled: bool = True
    model_id: str | None = None
    api_base: str | None = None
    completions_path: str = "/completions"
    api_key_env: str | None = None
    timeout_seconds: float = 60.0
    max_retries: int = 4
    backoff_base_seconds: float = 1.0
    generation: dict[str, Any] = field(default_factory=dict)
    n_permutations: int = 100
    seed: int = 42


@dataclass(frozen=True)
class DecoderEntry:
    name: str
    dataset_id: str
    cohort: str
    path: Path
    description: str


@dataclass(frozen=True)
class BenchmarkConfig:
    cache: CacheConfig
    models: dict[str, ModelEntry]
    decoders: dict[str, DecoderEntry]


def load_config(path: str | Path = "configs/models.yaml") -> BenchmarkConfig:
    """Load and validate the YAML model and decoder registry."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    cache_raw = raw.get("cache", {})
    cache = CacheConfig(
        directory=Path(cache_raw.get("directory", ".cache/api_responses")),
        enabled=bool(cache_raw.get("enabled", True)),
    )

    models: dict[str, ModelEntry] = {}
    for name, entry in raw.get("models", {}).items():
        models[name] = ModelEntry(
            name=name,
            kind=str(entry["kind"]),
            description=str(entry.get("description", "")),
            enabled=bool(entry.get("enabled", True)),
            model_id=entry.get("model_id"),
            api_base=entry.get("api_base"),
            completions_path=str(entry.get("completions_path", "/completions")),
            api_key_env=entry.get("api_key_env"),
            timeout_seconds=float(entry.get("timeout_seconds", 60.0)),
            max_retries=int(entry.get("max_retries", 4)),
            backoff_base_seconds=float(entry.get("backoff_base_seconds", 1.0)),
            generation=dict(entry.get("generation", {})),
            n_permutations=int(entry.get("n_permutations", 100)),
            seed=int(entry.get("seed", 42)),
        )

    decoders: dict[str, DecoderEntry] = {}
    for name, entry in raw.get("decoders", {}).items():
        decoders[name] = DecoderEntry(
            name=name,
            dataset_id=str(entry["dataset_id"]),
            cohort=str(entry["cohort"]),
            path=Path(entry["path"]),
            description=str(entry.get("description", "")),
        )

    return BenchmarkConfig(cache=cache, models=models, decoders=decoders)
