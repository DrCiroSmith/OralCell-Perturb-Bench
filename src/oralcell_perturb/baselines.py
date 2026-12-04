"""Mandatory Null #1 (mean_shift_baseline) and Null #2 (permuted_null_control)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

from oralcell_perturb.decoder import DecoderPrediction
from oralcell_perturb.metrics import exact_permutation_pvalue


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
    """Mandatory Null #2: exact (k+1)/(n+1) permutation p-value across N perturbations."""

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
