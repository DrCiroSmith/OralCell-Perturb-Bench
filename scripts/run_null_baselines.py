"""Run $0 API cost empirical MeanShiftBaseline and PermutedResidualNull on multi-donor GEO cohorts."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from oralcell_perturb.baselines import MeanShiftBaseline, PermutedResidualNull
from oralcell_perturb.decoder import ExpressionDecoder
from oralcell_perturb.metrics import pearson_delta, spearman_rank


def _eval_cohort_decoder(
    ctrl_matrix: np.ndarray,
    true_delta: np.ndarray,
    mean_vec: np.ndarray,
    n_permutations: int = 100,
) -> dict[str, float]:
    null_model = MeanShiftBaseline(mean_vec)
    perm_ctrl = PermutedResidualNull(n_permutations=n_permutations, seed=42)

    pearsons: list[float] = []
    spearmans: list[float] = []
    min_pred = float("inf")

    for cell_vec in ctrl_matrix:
        pred = null_model.predict(cell_vec)
        min_pred = min(min_pred, float(np.min(pred.predicted_expr)))
        pearsons.append(pearson_delta(pred.delta, true_delta))
        spearmans.append(spearman_rank(pred.delta, true_delta))

    # Evaluate PermutedResidualNull on the cohort centroid cell for deterministic N=100 p-value
    centroid_ctrl = np.mean(ctrl_matrix, axis=0)
    centroid_pred = null_model.predict(centroid_ctrl)
    expressed_idx = np.where(centroid_ctrl > 0.1)[0]
    perm_res = perm_ctrl.evaluate(
        ctrl_expr=centroid_ctrl,
        baseline_expr=centroid_pred.predicted_expr,
        candidate_residual=np.zeros_like(centroid_ctrl),
        true_delta=true_delta,
        candidate_gene_indices=expressed_idx,
    )

    return {
        "n_cells": float(len(ctrl_matrix)),
        "delta_0_pearson": float(np.mean(pearsons)),
        "delta_0_spearman": float(np.mean(spearmans)),
        "residual_perm_p_value": perm_res.p_value,
        "min_predicted_expr": min_pred,
    }


def run_empirical_baselines() -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    hf_decoders = Path("data/hf_artifacts/decoders")
    cohort_dir = Path("data/cohorts")

    # 1. Cohort 1: GSE103322 OSCC p-EMT -> Epithelial reversal
    oscc = np.load(cohort_dir / "gse103322_oscc_pemt.npz", allow_pickle=False)
    oscc_genes = [str(g) for g in oscc["genes"]]
    pemt_expr = oscc["pemt_expr"].astype(np.float64)
    non_pemt_expr = oscc["non_pemt_expr"].astype(np.float64)
    true_oscc_delta = np.mean(non_pemt_expr, axis=0) - np.mean(pemt_expr, axis=0)

    for dec_name in ("tahoe", "sciplex"):
        dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
        mean_vec = dec.mean_delta_vector(oscc_genes)
        results[f"oscc_pemt/{dec_name}"] = _eval_cohort_decoder(
            pemt_expr, true_oscc_delta, mean_vec
        )

    # 2. Cohort 2: Multi-donor GSE164241 Healthy (3 donors) vs Periodontitis (3 donors) leukocytes
    imm = np.load(cohort_dir / "gse164241_gingival_immune.npz", allow_pickle=False)
    imm_genes = [str(g) for g in imm["genes"]]
    healthy_expr = imm["healthy_expr"].astype(np.float64)
    perio_expr = imm["perio_expr"].astype(np.float64)
    true_imm_delta = np.mean(perio_expr, axis=0) - np.mean(healthy_expr, axis=0)

    for dec_name in ("parse", "dong"):
        dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
        mean_vec = dec.mean_delta_vector(imm_genes)
        results[f"periodontitis_immune/{dec_name}"] = _eval_cohort_decoder(
            healthy_expr, true_imm_delta, mean_vec
        )

    return results


if __name__ == "__main__":
    summary = run_empirical_baselines()
    print(json.dumps(summary, indent=2, sort_keys=True))
