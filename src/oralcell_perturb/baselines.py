"""Mandatory Null #1 (mean_shift_baseline) and Null #2 (PermutedResidualNull)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

from oralcell_perturb.decoder import DecoderPrediction
from oralcell_perturb.metrics import exact_permutation_pvalue, pearson_delta


class MeanShiftBaseline:
    """Mandatory Null #1 (0 API cost): predicts 0 residual beyond mean_delta_global."""

    def __init__(self, mean_delta_global: np.ndarray) -> None:
        self.mean_delta_global = np.asarray(mean_delta_global, dtype=np.float64)

    def predict(self, baseline: np.ndarray) -> DecoderPrediction:
        base = np.asarray(baseline, dtype=np.float64)
        raw_delta = np.broadcast_to(self.mean_delta_global, base.shape).copy()
        predicted_expr = np.maximum(0.0, base + raw_delta)
        delta = predicted_expr - base
        return DecoderPrediction(
            predicted_expr=predicted_expr,
            delta=delta,
            raw_delta=raw_delta,
        )


@dataclass(frozen=True)
class PermutationNullResult:
    observed_score: float
    null_scores: tuple[float, ...]
    p_value: float
    n_permutations: int


class PermutedNullControl:
    """Generic permutation control computing exact (k+1)/(n+1) p-value."""

    def __init__(self, n_permutations: int = 100, seed: int = 42) -> None:
        if n_permutations <= 0:
            raise ValueError("n_permutations must be positive.")
        self.n_permutations = n_permutations
        self.seed = seed

    def evaluate(
        self,
        observed_score: float,
        housekeeping_pool: Sequence[str],
        score_fn: Callable[[str], float],
    ) -> PermutationNullResult:
        if not housekeeping_pool:
            raise ValueError("housekeeping_pool must not be empty.")

        rng = np.random.default_rng(self.seed)
        indices = rng.integers(0, len(housekeeping_pool), size=self.n_permutations)
        null_scores = tuple(float(score_fn(housekeeping_pool[int(idx)])) for idx in indices)
        p_val = exact_permutation_pvalue(observed_score, null_scores)
        return PermutationNullResult(
            observed_score=float(observed_score),
            null_scores=null_scores,
            p_value=p_val,
            n_permutations=self.n_permutations,
        )


class PermutedResidualNull:
    """Mandatory Null #2: holds mean_delta_global intact and permutes only residual shifts."""

    def __init__(self, n_permutations: int = 100, seed: int = 42) -> None:
        if n_permutations <= 0:
            raise ValueError("n_permutations must be positive.")
        self.n_permutations = n_permutations
        self.seed = seed

    def evaluate(
        self,
        ctrl_expr: np.ndarray,
        baseline_expr: np.ndarray,
        candidate_residual: np.ndarray,
        true_delta: np.ndarray,
        candidate_gene_indices: Sequence[int] | None = None,
    ) -> PermutationNullResult:
        """Compare candidate residual gain over MeanShiftBaseline against permuted residuals."""
        ctrl = np.asarray(ctrl_expr, dtype=np.float64)
        base = np.asarray(baseline_expr, dtype=np.float64)
        res = np.asarray(candidate_residual, dtype=np.float64)
        truth = np.asarray(true_delta, dtype=np.float64)

        base_delta = base - ctrl
        base_pearson = pearson_delta(base_delta, truth)

        cand_expr = np.maximum(0.0, base + res)
        cand_delta = cand_expr - ctrl
        observed_gain = pearson_delta(cand_delta, truth) - base_pearson

        rng = np.random.default_rng(self.seed)
        n_genes = ctrl.size
        pool = (
            np.asarray(list(candidate_gene_indices), dtype=np.int64)
            if candidate_gene_indices is not None and len(candidate_gene_indices) > 0
            else np.arange(n_genes, dtype=np.int64)
        )

        # If candidate residual is zero (MeanShiftBaseline), permute small symmetric +/- shifts
        # on random genes so the null distribution is centered near 0 gain (p ~ 0.50).
        nonzero_vals = res[res != 0.0]
        if nonzero_vals.size == 0:
            k_active = min(20, pool.size)
            mag = max(1e-3, float(np.std(truth)) * 0.05)
            null_gains: list[float] = []
            for _ in range(self.n_permutations):
                chosen = rng.choice(pool, size=k_active, replace=False)
                signs = rng.choice(np.array([-1.0, 1.0]), size=k_active)
                perm_res = np.zeros_like(res)
                perm_res[chosen] = signs * mag
                perm_expr = np.maximum(0.0, base + perm_res)
                null_gains.append(pearson_delta(perm_expr - ctrl, truth) - base_pearson)
        else:
            k_active = min(nonzero_vals.size, pool.size)
            null_gains = []
            for _ in range(self.n_permutations):
                chosen = rng.choice(pool, size=k_active, replace=False)
                shuffled_vals = rng.permutation(nonzero_vals)[:k_active]
                perm_res = np.zeros_like(res)
                perm_res[chosen] = shuffled_vals
                perm_expr = np.maximum(0.0, base + perm_res)
                null_gains.append(pearson_delta(perm_expr - ctrl, truth) - base_pearson)

        p_val = exact_permutation_pvalue(observed_gain, null_gains)
        return PermutationNullResult(
            observed_score=float(observed_gain),
            null_scores=tuple(null_gains),
            p_value=p_val,
            n_permutations=self.n_permutations,
        )
