"""Benchmark evaluation runner enforcing pre-registered disproof gates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from oralcell_perturb.baselines import MeanShiftBaseline, PermutedNullControl
from oralcell_perturb.metrics import pearson_delta, spearman_rank


@dataclass(frozen=True)
class GateEvaluation:
    candidate_pearson_delta: float
    null_pearson_delta: float
    candidate_spearman_rank: float
    null_spearman_rank: float
    permutation_p_value: float
    non_negative_expr: bool
    passed_all_gates: bool


def evaluate_disproof_gates(
    candidate_pred_expr: np.ndarray,
    candidate_delta: np.ndarray,
    true_delta: np.ndarray,
    baseline_expr: np.ndarray,
    mean_delta_global: np.ndarray,
    housekeeping_pool: Sequence[str],
    null_score_fn,
    n_permutations: int = 100,
    seed: int = 42,
    alpha: float = 0.05,
) -> GateEvaluation:
    """Evaluate Gates 1, 2, and 3 against MeanShiftBaseline and PermutedNullControl."""
    null_model = MeanShiftBaseline(mean_delta_global)
    null_pred = null_model.predict(baseline_expr)

    cand_p = pearson_delta(candidate_delta, true_delta)
    null_p = pearson_delta(null_pred.delta, true_delta)
    cand_s = spearman_rank(candidate_delta, true_delta)
    null_s = spearman_rank(null_pred.delta, true_delta)

    perm_ctrl = PermutedNullControl(n_permutations=n_permutations, seed=seed)
    perm_res = perm_ctrl.evaluate(cand_p, housekeeping_pool, null_score_fn)

    non_neg = bool(np.all(candidate_pred_expr >= 0.0) and np.all(np.isfinite(candidate_pred_expr)))
    passed = (
        (cand_p > null_p)
        and (cand_s > null_s)
        and (perm_res.p_value < alpha)
        and non_neg
    )

    return GateEvaluation(
        candidate_pearson_delta=cand_p,
        null_pearson_delta=null_p,
        candidate_spearman_rank=cand_s,
        null_spearman_rank=null_s,
        permutation_p_value=perm_res.p_value,
        non_negative_expr=non_neg,
        passed_all_gates=passed,
    )
