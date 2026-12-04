"""Property and unit tests for pure-NumPy ExpressionDecoder."""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import given, settings, strategies as st
import numpy as np
import pytest

from oralcell_perturb.decoder import (
    DecoderLayer,
    ExpressionDecoder,
    reconstruct_expression,
    soft_clamp_exp,
)


def _build_test_decoder(in_dim: int = 4, hidden_dim: int = 6, out_dim: int = 4) -> ExpressionDecoder:
    rng = np.random.default_rng(123)
    layers = [
        DecoderLayer(
            kind="batchnorm1d",
            params={
                "running_mean": rng.normal(0.0, 1.0, size=in_dim),
                "running_var": rng.uniform(0.1, 2.0, size=in_dim),
                "weight": rng.normal(1.0, 0.2, size=in_dim),
                "bias": rng.normal(0.0, 0.1, size=in_dim),
            },
        ),
        DecoderLayer(
            kind="linear",
            params={
                "weight": rng.normal(0.0, 0.5, size=(hidden_dim, in_dim)),
                "bias": rng.normal(0.0, 0.1, size=hidden_dim),
            },
        ),
        DecoderLayer(kind="relu", params={}),
        DecoderLayer(
            kind="linear",
            params={
                "weight": rng.normal(0.0, 0.5, size=(out_dim, hidden_dim)),
                "bias": rng.normal(0.0, 0.1, size=out_dim),
            },
        ),
        DecoderLayer(kind="soft_clamp_exp", params={"max_val": np.array(20.0)}),
    ]
    mean_delta = rng.normal(0.0, 0.25, size=out_dim)
    return ExpressionDecoder(layers=layers, mean_delta_global=mean_delta)


_SHARED_DECODER = _build_test_decoder()


@settings(max_examples=500, deadline=None)
@given(
    features=st.lists(
        st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False),
        min_size=4,
        max_size=4,
    ),
    baseline=st.lists(
        st.floats(min_value=0.0, max_value=1e4, allow_nan=False, allow_infinity=False),
        min_size=4,
        max_size=4,
    ),
)
def test_decoder_non_negative_and_additive_invariant(
    features: list[float],
    baseline: list[float],
) -> None:
    feat_arr = np.asarray(features, dtype=np.float64)
    base_arr = np.asarray(baseline, dtype=np.float64)
    pred = _SHARED_DECODER.predict(feat_arr, base_arr)

    assert np.all(np.isfinite(pred.predicted_expr))
    assert np.all(pred.predicted_expr >= 0.0)
    assert np.allclose(pred.predicted_expr, base_arr + pred.delta, atol=1e-12, rtol=1e-12)


def test_soft_clamp_exp_continuity_and_bounds() -> None:
    x = np.array([-100.0, -1.0, 0.0, 5.0, 100.0])
    y = soft_clamp_exp(x, max_val=20.0)
    assert y[0] > -1.0 - 1e-12
    assert np.isclose(y[2], 0.0)
    assert np.isclose(y[3], 5.0)
    assert np.isclose(y[4], 20.0)


def test_decoder_from_directory_json(tmp_path: Path) -> None:
    weights = {
        "gene_names": ["CDH1", "SNAI2"],
        "layers": [
            {
                "kind": "batchnorm1d",
                "params": {
                    "running_mean": [0.0, 0.0],
                    "running_var": [1.0, 1.0],
                    "weight": [1.0, 1.0],
                    "bias": [0.0, 0.0],
                },
            },
            {
                "kind": "linear",
                "params": {
                    "weight": [[1.0, 0.0], [0.0, -1.0]],
                    "bias": [0.5, -0.5],
                },
            },
            {"kind": "relu", "params": {}},
            {"kind": "soft_clamp_exp", "params": {"max_val": 20.0}},
        ],
    }
    (tmp_path / "decoder_weights.json").write_text(json.dumps(weights), encoding="utf-8")
    (tmp_path / "mean_delta_global.json").write_text(json.dumps([0.1, -0.2]), encoding="utf-8")
    (tmp_path / "kg_sentences.json").write_text(
        json.dumps({"EZH2": "EZH2 knockdown reverses OSCC p-EMT."}), encoding="utf-8"
    )

    dec = ExpressionDecoder.from_directory(tmp_path)
    out = dec.predict(np.array([1.0, 2.0]), np.array([0.0, 0.1]))
    assert np.all(out.predicted_expr >= 0.0)
    assert np.allclose(out.predicted_expr, np.array([1.6, 0.0]))
    assert dec.kg_sentences["EZH2"].startswith("EZH2 knockdown")


_HF_ARTIFACTS = Path("data/hf_artifacts")


@pytest.mark.skipif(
    not (_HF_ARTIFACTS / "controls_sample.json").exists(),
    reason="HF artifacts not fetched locally",
)
@pytest.mark.parametrize("decoder_name", ["tahoe", "sciplex", "parse", "dong"])
def test_real_cellgemma_safetensors_decoder_zero_shape_mismatch(decoder_name: str) -> None:
    dec = ExpressionDecoder.from_directory(_HF_ARTIFACTS / "decoders" / decoder_name)
    assert dec.input_dim == 12

    controls = json.loads((_HF_ARTIFACTS / "controls_sample.json").read_text(encoding="utf-8"))
    ds = controls.get(decoder_name, controls["tahoe"])
    genes = [g.upper() for g in ds["genes"]]
    ctrl_expr = np.array(ds["cells"][0]["expression"], dtype=np.float64)
    baseline = np.maximum(0.0, ctrl_expr + dec.mean_delta_vector(genes))

    pred_expr, pred_lfc = reconstruct_expression(
        f"+{genes[0]} +{genes[1]} -{genes[2]}",
        genes,
        ctrl_expr,
        baseline,
        dec,
    )
    assert pred_expr.shape == ctrl_expr.shape
    assert pred_lfc.shape == ctrl_expr.shape
    assert np.all(np.isfinite(pred_expr))
    assert np.all(pred_expr >= 0.0)
