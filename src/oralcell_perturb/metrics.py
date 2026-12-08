"""Pure-NumPy evaluation metrics and exact permutation p-value."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def _rankdata_average(values: np.ndarray) -> np.ndarray:
    """Compute 1-based average ranks in pure NumPy without SciPy."""
    arr = np.asarray(values, dtype=np.float64)
    n = arr.size
    if n == 0:
        return np.array([], dtype=np.float64)

    order = np.argsort(arr, kind="mergesort")
    sorted_vals = arr[order]
    ranks = np.empty(n, dtype=np.float64)

    i = 0
    while i < n:
        j = i + 1
        while j < n and sorted_vals[j] == sorted_vals[i]:
            j += 1
        avg_rank = 0.5 * (i + j - 1) + 1.0
        ranks[order[i:j]] = avg_rank
        i = j
    return ranks


def pearson_delta(pred_delta: np.ndarray, true_delta: np.ndarray) -> float:
    """Compute Pearson correlation between predicted and true expression deltas."""
    x = np.asarray(pred_delta, dtype=np.float64).ravel()
    y = np.asarray(true_delta, dtype=np.float64).ravel()
    if x.size != y.size:
        raise ValueError("pred_delta and true_delta must have identical length.")
    if x.size < 2:
        return 0.0

    xc = x - np.mean(x)
    yc = y - np.mean(y)
    denom = float(np.sqrt(np.sum(xc * xc) * np.sum(yc * yc)))
    if denom == 0.0:
        return 0.0
    return float(np.sum(xc * yc) / denom)


def spearman_rank(pred_scores: np.ndarray, true_scores: np.ndarray) -> float:
    """Compute Spearman rank correlation in pure NumPy."""
    x = np.asarray(pred_scores, dtype=np.float64).ravel()
    y = np.asarray(true_scores, dtype=np.float64).ravel()
    if x.size != y.size:
        raise ValueError("pred_scores and true_scores must have identical length.")
    if x.size < 2:
        return 0.0
    return pearson_delta(_rankdata_average(x), _rankdata_average(y))


def recall_at_k(
    predicted_genes: Sequence[str],
    target_genes: Sequence[str],
    k: int = 50,
) -> float:
    """Compute Stage 1 Recall@K over ranked gene symbols."""
    if k <= 0 or not target_genes:
        return 0.0
    top_pred = set(predicted_genes[:k])
    targets = set(target_genes)
    return float(len(top_pred & targets) / len(targets))


def mann_whitney_u(x: Sequence[float], y: Sequence[float]) -> dict[str, float]:
    """Two-sample Mann-Whitney U in pure NumPy (normal approximation with tie correction).

    Returns U for ``x``, the common-language effect size ``auc = U / (n_x * n_y)``
    (probability that a random ``x`` exceeds a random ``y``, ties counted as half),
    the tie-corrected z score, and the two-sided p-value.
    """
    xa = np.asarray(x, dtype=np.float64).ravel()
    ya = np.asarray(y, dtype=np.float64).ravel()
    n1, n2 = xa.size, ya.size
    if n1 == 0 or n2 == 0:
        raise ValueError("Both samples must be non-empty.")
    pooled = np.concatenate([xa, ya])
    ranks = _rankdata_average(pooled)
    u = float(np.sum(ranks[:n1]) - n1 * (n1 + 1) / 2.0)
    n = n1 + n2
    _, counts = np.unique(pooled, return_counts=True)
    tie_term = float(np.sum(counts.astype(np.float64) ** 3 - counts))
    var = n1 * n2 / 12.0 * ((n + 1) - tie_term / (n * (n - 1))) if n > 1 else 0.0
    mu = n1 * n2 / 2.0
    if var <= 0.0:
        z, p = 0.0, 1.0
    else:
        z = (u - mu) / math.sqrt(var)
        p = min(1.0, math.erfc(abs(z) / math.sqrt(2.0)))
    return {"u": u, "auc": u / (n1 * n2), "z": z, "p_two_sided": p, "n_x": float(n1), "n_y": float(n2)}


def exact_permutation_pvalue(
    observed_score: float,
    null_scores: Sequence[float],
) -> float:
    """Compute exact permutation p-value: (k + 1) / (n + 1)."""
    n = len(null_scores)
    if n == 0:
        raise ValueError("null_scores must contain at least one permutation.")
    k = sum(1 for score in null_scores if float(score) >= float(observed_score))
    return float((k + 1) / (n + 1))
