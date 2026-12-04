"""Run $0 API cost empirical MeanShiftBaseline and PermutedNullControl on real GEO cohorts."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from oralcell_perturb.baselines import MeanShiftBaseline, PermutedNullControl
from oralcell_perturb.decoder import ExpressionDecoder
from oralcell_perturb.metrics import pearson_delta, spearman_rank


def run_empirical_baselines() -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    hf_decoders = Path("data/hf_artifacts/decoders")
    cohort_dir = Path("data/cohorts")

    # 1. Cohort 1: GSE103322 OSCC p-EMT -> Epithelial reversal
    oscc = np.load(cohort_dir / "gse103322_oscc_pemt.npz", allow_pickle=False)
    oscc_genes = [str(g) for g in oscc["genes"]]
    pemt_expr = oscc["pemt_expr"].astype(np.float64)
    non_pemt_expr = oscc["non_pemt_expr"].astype(np.float64)

    # Empirical target delta: shift from malignant p-EMT cells toward non-p-EMT epithelial centroid
    epi_centroid = np.mean(non_pemt_expr, axis=0)
    pemt_centroid = np.mean(pemt_expr, axis=0)
    true_oscc_delta = epi_centroid - pemt_centroid

    # Select housekeeping/random gene pool from non-zero genes
    expressed_mask = pemt_centroid > 0.1
    hk_pool = [oscc_genes[i] for i in np.where(expressed_mask)[0][:200]]
    gene_to_idx = {g: i for i, g in enumerate(oscc_genes)}

    for dec_name in ("tahoe", "sciplex"):
        dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
        mean_vec = dec.mean_delta_vector(oscc_genes)
        null_model = MeanShiftBaseline(mean_vec)

        # Evaluate per-cell MeanShiftBaseline against true_oscc_delta
        pearsons = []
        spearmans = []
        min_pred = float("inf")
        for cell_vec in pemt_expr:
            pred = null_model.predict(cell_vec)
            min_pred = min(min_pred, float(np.min(pred.predicted_expr)))
            pearsons.append(pearson_delta(pred.delta, true_oscc_delta))
            spearmans.append(spearman_rank(pred.delta, true_oscc_delta))

        mean_p = float(np.mean(pearsons))
        mean_s = float(np.mean(spearmans))

        def _hk_score_oscc(hk_gene: str) -> float:
            # Perturbing a single random housekeeping gene by -1.0 log unit
            synth_delta = np.zeros_like(true_oscc_delta)
            synth_delta[gene_to_idx[hk_gene]] = -1.0
            return pearson_delta(synth_delta, true_oscc_delta)

        perm = PermutedNullControl(n_permutations=100, seed=42).evaluate(
            mean_p, hk_pool, _hk_score_oscc
        )
        results[f"oscc_pemt/{dec_name}"] = {
            "n_cells": float(len(pemt_expr)),
            "mean_pearson_delta": mean_p,
            "mean_spearman_rank": mean_s,
            "perm_p_value": perm.p_value,
            "min_predicted_expr": min_pred,
        }

    # 2. Cohort 2: GSE164241 Gingival Immune leukocytes
    imm = np.load(cohort_dir / "gse164241_gingival_immune.npz", allow_pickle=False)
    imm_genes = [str(g) for g in imm["genes"]]
    imm_expr = imm["immune_expr"].astype(np.float64)
    imm_centroid = np.mean(imm_expr, axis=0)
    # Empirical cell-to-centroid deviation as zero-API reference target
    true_imm_delta = imm_expr[0] - imm_centroid

    imm_hk_mask = imm_centroid > 0.1
    imm_hk_pool = [imm_genes[i] for i in np.where(imm_hk_mask)[0][:200]]
    imm_g2i = {g: i for i, g in enumerate(imm_genes)}

    for dec_name in ("parse", "dong"):
        dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
        mean_vec = dec.mean_delta_vector(imm_genes)
        null_model = MeanShiftBaseline(mean_vec)

        pearsons = []
        spearmans = []
        min_pred = float("inf")
        for cell_vec in imm_expr:
            pred = null_model.predict(cell_vec)
            min_pred = min(min_pred, float(np.min(pred.predicted_expr)))
            pearsons.append(pearson_delta(pred.delta, true_imm_delta))
            spearmans.append(spearman_rank(pred.delta, true_imm_delta))

        mean_p = float(np.mean(pearsons))
        mean_s = float(np.mean(spearmans))

        def _hk_score_imm(hk_gene: str) -> float:
            synth_delta = np.zeros_like(true_imm_delta)
            synth_delta[imm_g2i[hk_gene]] = -1.0
            return pearson_delta(synth_delta, true_imm_delta)

        perm = PermutedNullControl(n_permutations=100, seed=42).evaluate(
            mean_p, imm_hk_pool, _hk_score_imm
        )
        results[f"periodontitis_immune/{dec_name}"] = {
            "n_cells": float(len(imm_expr)),
            "mean_pearson_delta": mean_p,
            "mean_spearman_rank": mean_s,
            "perm_p_value": perm.p_value,
            "min_predicted_expr": min_pred,
        }

    return results


if __name__ == "__main__":
    summary = run_empirical_baselines()
    print(json.dumps(summary, indent=2, sort_keys=True))
