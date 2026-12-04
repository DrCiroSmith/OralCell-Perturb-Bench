"""Tests for human oral cohorts, mandatory null baselines, and disproof gates."""

from __future__ import annotations

import numpy as np

from oralcell_perturb.baselines import (
    MeanShiftBaseline,
    PermutedNullControl,
    PermutedResidualNull,
)
from oralcell_perturb.cli import main as cli_main
from oralcell_perturb.cohorts import (
    COHORT_REGISTRY,
    PerturbationTarget,
    build_cohort_samples,
    is_pemt_high_cell,
)
from oralcell_perturb.config import load_config
from oralcell_perturb.metrics import pearson_delta, recall_at_k, spearman_rank
from oralcell_perturb.runner import evaluate_disproof_gates


def test_cohorts_strip_bacterial_transcripts_and_detect_pemt() -> None:
    assert "oscc_pemt" in COHORT_REGISTRY
    assert "periodontitis_immune" in COHORT_REGISTRY

    target = PerturbationTarget("EZH2_KD", "genetic_kd", "EZH2")
    samples = build_cohort_samples(
        "oscc_pemt",
        [
            (
                "cell_1",
                "GSE103322",
                {"LAMB3": 7.5, "SNAI2": 6.0, "VIM": 8.0, "SERPINE1": 5.5, "CDH1": 0.4, "PG_001": 99.0},
                target,
            )
        ],
    )
    assert len(samples) == 1
    assert "PG_001" not in samples[0].expression
    assert is_pemt_high_cell(samples[0].expression)


def test_models_yaml_loads_cleanly() -> None:
    cfg = load_config("configs/models.yaml")
    assert "mean_shift_baseline" in cfg.models
    assert "permuted_null_control" in cfg.models
    assert "cellgemma_remote_api" in cfg.models
    assert cfg.models["cellgemma_remote_api"].model_id == "google/cellgemma-e4b"
    assert "tahoe_epithelial" in cfg.decoders


def test_disproof_gates_and_baselines() -> None:
    baseline = np.array([1.0, 2.0, 3.0, 4.0])
    mean_delta = np.array([0.1, 0.1, 0.1, 0.1])
    true_delta = np.array([0.8, -0.5, 0.3, -0.9])
    cand_delta = np.array([0.75, -0.45, 0.25, -0.85])
    cand_expr = np.maximum(0.0, baseline + cand_delta)

    null_model = MeanShiftBaseline(mean_delta)
    null_out = null_model.predict(baseline)
    assert np.all(null_out.predicted_expr >= 0.0)

    pool = [f"HK_{i}" for i in range(20)]
    res = evaluate_disproof_gates(
        candidate_pred_expr=cand_expr,
        candidate_delta=cand_delta,
        true_delta=true_delta,
        baseline_expr=baseline,
        mean_delta_global=mean_delta,
        housekeeping_pool=pool,
        null_score_fn=lambda name: 0.05,
        n_permutations=100,
    )
    assert res.passed_all_gates is True
    assert res.permutation_p_value == (0 + 1) / (100 + 1)
    assert recall_at_k(["CDH1", "EZH2", "VIM"], ["CDH1", "VIM"], k=2) == 0.5
    assert pearson_delta(cand_delta, true_delta) > 0.99
    assert spearman_rank(cand_delta, true_delta) > 0.99

    perm = PermutedNullControl(n_permutations=100, seed=42).evaluate(
        0.95, pool, lambda _: 0.1
    )
    assert perm.n_permutations == 100
    assert perm.p_value < 0.05


def test_permuted_residual_null_zero_residual_is_non_significant() -> None:
    rng = np.random.default_rng(7)
    ctrl = rng.uniform(0.0, 5.0, size=200)
    mean_delta = rng.normal(0.0, 0.2, size=200)
    baseline = np.maximum(0.0, ctrl + mean_delta)
    true_delta = rng.normal(0.0, 1.0, size=200)

    res = PermutedResidualNull(n_permutations=100, seed=42).evaluate(
        ctrl_expr=ctrl,
        baseline_expr=baseline,
        candidate_residual=np.zeros_like(ctrl),
        true_delta=true_delta,
    )
    assert res.observed_score == 0.0
    assert res.p_value >= 0.20


def test_cli_dry_run_api_never_prints_secrets(monkeypatch, capsys) -> None:
    monkeypatch.setenv("HF_TOKEN", "super-secret-token-value-12345")
    rc = cli_main(["-" * 2 + "dry-run-api"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "HF_TOKEN: SET" in out
    assert "super-secret-token-value-12345" not in out
    assert "10-cell pilot" in out
    assert "50-cell full" in out
