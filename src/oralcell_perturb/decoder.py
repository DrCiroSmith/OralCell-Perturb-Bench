"""Stage 2 pure-NumPy ExpressionDecoder (BatchNorm1d + Linear + ReLU + exp soft-clamp)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np


def soft_clamp_exp(x: np.ndarray, max_val: float = 20.0) -> np.ndarray:
    """Apply smooth exp soft-clamp: exp(x) - 1 for x < 0, linear capped at max_val for x >= 0."""
    arr = np.asarray(x, dtype=np.float64)
    neg = np.exp(np.clip(arr, -50.0, 0.0)) - 1.0
    pos = np.minimum(arr, max_val)
    return np.where(arr < 0.0, neg, pos)


def batch_norm_1d(
    x: np.ndarray,
    running_mean: np.ndarray,
    running_var: np.ndarray,
    weight: np.ndarray | None = None,
    bias: np.ndarray | None = None,
    eps: float = 1e-5,
) -> np.ndarray:
    """Eval-mode BatchNorm1d matching PyTorch's exact inference formula."""
    normed = (x - running_mean) / np.sqrt(running_var + eps)
    if weight is not None:
        normed = normed * weight
    if bias is not None:
        normed = normed + bias
    return normed


@dataclass(frozen=True)
class DecoderLayer:
    """Single parameterized layer in the ExpressionDecoder MLP."""

    kind: str  # "batchnorm1d", "linear", "relu", "soft_clamp_exp"
    params: dict[str, np.ndarray]


@dataclass(frozen=True)
class DecoderPrediction:
    """Output of Stage 2 reconstruction."""

    predicted_expr: np.ndarray
    delta: np.ndarray
    raw_delta: np.ndarray


class ExpressionDecoder:
    """Pure-NumPy CPU ExpressionDecoder (<5 MB weights, <10 ms forward pass)."""

    def __init__(
        self,
        layers: Sequence[DecoderLayer],
        mean_delta_global: np.ndarray | None = None,
        gene_names: Sequence[str] | None = None,
        kg_sentences: dict[str, str] | None = None,
        eps: float = 1e-5,
    ) -> None:
        self.layers = list(layers)
        self.mean_delta_global = (
            np.asarray(mean_delta_global, dtype=np.float64)
            if mean_delta_global is not None
            else None
        )
        self.gene_names = list(gene_names) if gene_names is not None else []
        self.kg_sentences = dict(kg_sentences) if kg_sentences is not None else {}
        self.eps = eps

    @classmethod
    def from_directory(cls, decoder_dir: str | Path) -> ExpressionDecoder:
        """Load tiny JSON/NPZ decoder weights, mean_delta_global.json, and kg_sentences.json."""
        root = Path(decoder_dir)
        weights_json = root / "decoder_weights.json"
        weights_npz = root / "decoder_weights.npz"

        layers: list[DecoderLayer] = []
        gene_names: list[str] = []

        if weights_json.exists():
            spec = json.loads(weights_json.read_text(encoding="utf-8"))
            gene_names = list(spec.get("gene_names", []))
            for layer_spec in spec.get("layers", []):
                params = {
                    k: np.asarray(v, dtype=np.float64)
                    for k, v in layer_spec.get("params", {}).items()
                }
                layers.append(DecoderLayer(kind=str(layer_spec["kind"]), params=params))
        elif weights_npz.exists():
            data = np.load(weights_npz, allow_pickle=False)
            meta = json.loads((root / "decoder_meta.json").read_text(encoding="utf-8"))
            gene_names = list(meta.get("gene_names", []))
            for idx, layer_spec in enumerate(meta.get("layers", [])):
                params = {}
                for pname in layer_spec.get("param_keys", []):
                    params[pname] = np.asarray(data[f"layer_{idx}_{pname}"], dtype=np.float64)
                layers.append(DecoderLayer(kind=str(layer_spec["kind"]), params=params))
        else:
            raise FileNotFoundError(
                f"No decoder_weights.json or decoder_weights.npz found in {root}"
            )

        mean_delta_path = root / "mean_delta_global.json"
        mean_delta_global = None
        if mean_delta_path.exists():
            md_raw = json.loads(mean_delta_path.read_text(encoding="utf-8"))
            if isinstance(md_raw, dict) and "mean_delta" in md_raw:
                mean_delta_global = np.asarray(md_raw["mean_delta"], dtype=np.float64)
            else:
                mean_delta_global = np.asarray(md_raw, dtype=np.float64)

        kg_path = root / "kg_sentences.json"
        kg_sentences = (
            json.loads(kg_path.read_text(encoding="utf-8")) if kg_path.exists() else {}
        )

        return cls(
            layers=layers,
            mean_delta_global=mean_delta_global,
            gene_names=gene_names,
            kg_sentences=kg_sentences,
        )

    def forward_raw_delta(self, features: np.ndarray) -> np.ndarray:
        """Run pure-NumPy BatchNorm1d + Linear + ReLU + exp soft-clamp forward pass."""
        x = np.asarray(features, dtype=np.float64)
        for layer in self.layers:
            if layer.kind == "batchnorm1d":
                x = batch_norm_1d(
                    x,
                    running_mean=layer.params["running_mean"],
                    running_var=layer.params["running_var"],
                    weight=layer.params.get("weight"),
                    bias=layer.params.get("bias"),
                    eps=self.eps,
                )
            elif layer.kind == "linear":
                x = x @ layer.params["weight"].T + layer.params["bias"]
            elif layer.kind == "relu":
                x = np.maximum(0.0, x)
            elif layer.kind == "soft_clamp_exp":
                max_val = float(layer.params["max_val"]) if "max_val" in layer.params else 20.0
                x = soft_clamp_exp(x, max_val=max_val)
            else:
                raise ValueError(f"Unsupported ExpressionDecoder layer kind: {layer.kind}")
        return x

    def predict(
        self,
        features: np.ndarray,
        baseline: np.ndarray,
    ) -> DecoderPrediction:
        """Reconstruct non-negative predicted_expr = baseline + delta >= 0."""
        base = np.asarray(baseline, dtype=np.float64)
        raw_delta = self.forward_raw_delta(features)
        if self.mean_delta_global is not None:
            raw_delta = raw_delta + self.mean_delta_global

        predicted_expr = np.maximum(0.0, base + raw_delta)
        delta = predicted_expr - base
        return DecoderPrediction(
            predicted_expr=predicted_expr,
            delta=delta,
            raw_delta=raw_delta,
        )
