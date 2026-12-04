"""Stage 2 pure-NumPy ExpressionDecoder (BatchNorm1d + Linear + ReLU + exp soft-clamp)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import struct
from typing import Mapping, Sequence

import numpy as np

_SAFETENSORS_DTYPES = {
    "F64": np.float64,
    "F32": np.float32,
    "F16": np.float16,
    "I64": np.int64,
    "I32": np.int32,
}

MEAN_GLOBAL_TASK_ONE_HOT = [0.0] * 7 + [1.0]


def read_safetensors_numpy(path: str | Path) -> dict[str, np.ndarray]:
    """Load a .safetensors file into NumPy arrays without PyTorch or external wheels."""
    raw = Path(path).read_bytes()
    header_len = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8 : 8 + header_len].decode("utf-8"))
    data_start = 8 + header_len

    tensors: dict[str, np.ndarray] = {}
    for name, meta in header.items():
        if name == "__metadata__":
            continue
        dtype = _SAFETENSORS_DTYPES[meta["dtype"]]
        start, end = meta["data_offsets"]
        arr = np.frombuffer(raw, dtype=dtype, count=(end - start) // np.dtype(dtype).itemsize, offset=data_start + start)
        tensors[name] = arr.reshape(meta["shape"]).copy()
    return tensors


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
        mean_delta_global: np.ndarray | dict[str, float] | None = None,
        gene_names: Sequence[str] | None = None,
        kg_sentences: dict[str, str] | None = None,
        eps: float = 1e-5,
        input_dim: int | None = None,
        max_exp_arg: float = 88.0,
    ) -> None:
        self.layers = list(layers)
        if isinstance(mean_delta_global, dict):
            self.mean_delta_dict: dict[str, float] | None = {
                k.upper(): float(v) for k, v in mean_delta_global.items()
            }
            self.mean_delta_global: np.ndarray | None = None
        elif mean_delta_global is not None:
            self.mean_delta_dict = None
            self.mean_delta_global = np.asarray(mean_delta_global, dtype=np.float64)
        else:
            self.mean_delta_dict = None
            self.mean_delta_global = None

        self.gene_names = list(gene_names) if gene_names is not None else []
        self.kg_sentences = dict(kg_sentences) if kg_sentences is not None else {}
        self.eps = eps
        self.input_dim = input_dim
        self.max_exp_arg = max_exp_arg

    @classmethod
    def from_directory(cls, decoder_dir: str | Path) -> ExpressionDecoder:
        """Load CellGemma .safetensors or JSON/NPZ decoder weights and metadata."""
        root = Path(decoder_dir)
        safetensors_path = root / "model.safetensors"
        weights_json = root / "decoder_weights.json"
        weights_npz = root / "decoder_weights.npz"
        config_path = root / "config.json"

        layers: list[DecoderLayer] = []
        gene_names: list[str] = []
        input_dim: int | None = None

        if safetensors_path.exists():
            if config_path.exists():
                cfg = json.loads(config_path.read_text(encoding="utf-8"))
                input_dim = int(cfg["input_dim"])
                hidden_dims = [int(h) for h in cfg["hidden_dims"]]
            else:
                hidden_dims = [32, 32, 32]

            tensors = read_safetensors_numpy(safetensors_path)
            bn_prefix = "bn0" if "bn0.running_mean" in tensors else "mlp.0"
            layers.append(
                DecoderLayer(
                    kind="batchnorm1d",
                    params={
                        "running_mean": tensors[f"{bn_prefix}.running_mean"].astype(np.float64),
                        "running_var": tensors[f"{bn_prefix}.running_var"].astype(np.float64),
                        "weight": tensors[f"{bn_prefix}.weight"].astype(np.float64),
                        "bias": tensors[f"{bn_prefix}.bias"].astype(np.float64),
                    },
                )
            )
            # Sequential indices: 0=bn0, 1=Linear, 2=ReLU, 3=Linear, 4=ReLU, ...
            linear_idx = 1
            for _ in hidden_dims:
                layers.append(
                    DecoderLayer(
                        kind="linear",
                        params={
                            "weight": tensors[f"mlp.{linear_idx}.weight"].astype(np.float64),
                            "bias": tensors[f"mlp.{linear_idx}.bias"].astype(np.float64),
                        },
                    )
                )
                layers.append(DecoderLayer(kind="relu", params={}))
                linear_idx += 2

            layers.append(
                DecoderLayer(
                    kind="linear",
                    params={
                        "weight": tensors[f"mlp.{linear_idx}.weight"].astype(np.float64),
                        "bias": tensors[f"mlp.{linear_idx}.bias"].astype(np.float64),
                    },
                )
            )
        elif weights_json.exists():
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
                f"No model.safetensors, decoder_weights.json, or decoder_weights.npz found in {root}"
            )

        mean_delta_path = root / "mean_delta_global.json"
        mean_delta_global: np.ndarray | dict[str, float] | None = None
        if mean_delta_path.exists():
            md_raw = json.loads(mean_delta_path.read_text(encoding="utf-8"))
            if isinstance(md_raw, dict) and "mean_delta" in md_raw and isinstance(md_raw["mean_delta"], list):
                mean_delta_global = np.asarray(md_raw["mean_delta"], dtype=np.float64)
            elif isinstance(md_raw, dict):
                mean_delta_global = {k.upper(): float(v) for k, v in md_raw.items()}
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
            input_dim=input_dim,
        )

    def mean_delta_vector(self, gene_names: Sequence[str]) -> np.ndarray:
        """Return aligned mean_delta_global vector for the given gene list."""
        if self.mean_delta_dict is not None:
            return np.array(
                [self.mean_delta_dict.get(g.upper(), 0.0) for g in gene_names],
                dtype=np.float64,
            )
        if self.mean_delta_global is not None:
            return self.mean_delta_global
        return np.zeros(len(gene_names), dtype=np.float64)

    def forward_raw_delta(self, features: np.ndarray) -> np.ndarray:
        """Run pure-NumPy BatchNorm1d + Linear + ReLU (+ optional soft_clamp_exp) forward pass."""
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

    def forward_cellgemma(
        self,
        features: np.ndarray,
        control_expression: np.ndarray,
    ) -> np.ndarray:
        """Exact DeepMind CellGemma ExpressionDecoder forward pass (concat ctrl + exp soft-clamp)."""
        eps_val = 1e-6
        feat = np.asarray(features, dtype=np.float64)
        ctrl = np.asarray(control_expression, dtype=np.float64).reshape(-1, 1)
        x = self.forward_raw_delta(np.concatenate([feat, ctrl], axis=1))
        ctrl_safe = ctrl - np.where(x >= 0.0, eps_val, -eps_val)
        exp_term = np.clip(x / ctrl_safe, a_min=None, a_max=self.max_exp_arg)
        neg_delta = ctrl_safe * (np.exp(exp_term) - 1.0)
        return np.where(x > 0.0, x, neg_delta) + eps_val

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


def parse_output_sentence(
    sentence: str,
    gene_to_idx: Mapping[str, int],
) -> tuple[list[str], list[str]]:
    """Split Stage 1 CellGemma +GENE / -GENE output into upregulated and downregulated lists."""
    tokens = sentence.split()
    up = [t[1:].upper() for t in tokens if t.startswith("+") and t[1:].upper() in gene_to_idx]
    down = [t[1:].upper() for t in tokens if t.startswith("-") and t[1:].upper() in gene_to_idx]
    return up, down


def reconstruct_expression(
    response_text: str,
    gene_names: Sequence[str],
    ctrl_expr: np.ndarray,
    baseline: np.ndarray,
    decoder: ExpressionDecoder,
) -> tuple[np.ndarray, np.ndarray]:
    """Reconstruct (predicted_expr, predicted_lfc) from Stage 1 +GENE/-GENE tokens in pure NumPy."""
    gene_to_idx = {g.upper(): i for i, g in enumerate(gene_names)}
    up, down = parse_output_sentence(response_text, gene_to_idx)

    residual_vec = np.zeros_like(baseline, dtype=np.float64)
    if up or down:
        features: list[list[float]] = []
        ctrl_vals: list[float] = []
        indices: list[int] = []
        for is_up, genes in ((1.0, up), (0.0, down)):
            for rank, gene in enumerate(genes):
                idx = gene_to_idx[gene]
                features.append(
                    [is_up, float(rank), float(len(up)), float(len(down))]
                    + MEAN_GLOBAL_TASK_ONE_HOT
                )
                ctrl_vals.append(float(baseline[idx]))
                indices.append(idx)

        deltas = decoder.forward_cellgemma(
            np.asarray(features, dtype=np.float64),
            np.asarray(ctrl_vals, dtype=np.float64),
        )
        residual_vec[indices] = deltas.reshape(-1)

    predicted_expr = np.maximum(0.0, np.asarray(baseline, dtype=np.float64) + residual_vec)
    return predicted_expr, predicted_expr - np.asarray(ctrl_expr, dtype=np.float64)
