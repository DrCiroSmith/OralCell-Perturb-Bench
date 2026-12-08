"""Execute live Stage 1 (Modal A100 CellGemma E4B) + Stage 2 (ExpressionDecoder) benchmark."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import time
from typing import Any

import numpy as np

from oralcell_perturb.api_client import RemoteCompletionsClient
from oralcell_perturb.baselines import MeanShiftBaseline, PermutedResidualNull
from oralcell_perturb.cache import DiskResponseCache
from oralcell_perturb.config import load_config
from oralcell_perturb.decoder import ExpressionDecoder, reconstruct_expression
from oralcell_perturb.metrics import pearson_delta, spearman_rank
from oralcell_perturb.prompt import build_perturbation_prompt

MODAL_API_BASE = "https://drcirosmith--oralcell-cellgemma-cellgemmaserver-web-app.us-east.modal.run/v1"


def _run_cohort(
    client: RemoteCompletionsClient,
    ctrl_matrix: np.ndarray,
    true_delta: np.ndarray,
    gene_names: list[str],
    perturbation_text: str,
    cell_context: str,
    decoder_names: tuple[str, ...],
    cohort_key: str,
    hf_decoders: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    stats = {
        "total_calls": 0,
        "live_http_calls": 0,
        "cache_hits": 0,
        "api_errors": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }

    completions: list[str] = []
    for cell_vec in ctrl_matrix:
        expr_map = {g: float(v) for g, v in zip(gene_names, cell_vec) if v > 0.0}
        prompt = build_perturbation_prompt(
            expression=expr_map,
            perturbation_text=perturbation_text,
            cell_context=cell_context,
            top_k=1000,
        )
        res = client.complete(prompt)
        completions.append(res.text)
        stats["total_calls"] += 1
        if res.cached:
            stats["cache_hits"] += 1
        else:
            stats["live_http_calls"] += 1
        usage = res.raw_response.get("usage") or {}
        stats["prompt_tokens"] += int(usage.get("prompt_tokens", 0))
        stats["completion_tokens"] += int(usage.get("completion_tokens", 0))
        stats["total_tokens"] += int(usage.get("total_tokens", 0))

    cohort_results: dict[str, dict[str, Any]] = {}
    perm_ctrl = PermutedResidualNull(n_permutations=100, seed=42)

    for dec_name in decoder_names:
        dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
        mean_vec = dec.mean_delta_vector(gene_names)
        null_model = MeanShiftBaseline(mean_vec)

        cand_pearsons: list[float] = []
        cand_spearmans: list[float] = []
        null_pearsons: list[float] = []
        null_spearmans: list[float] = []
        min_cand_pred = float("inf")
        min_null_pred = float("inf")
        cand_deltas: list[np.ndarray] = []

        for cell_vec, resp_text in zip(ctrl_matrix, completions):
            null_pred = null_model.predict(cell_vec)
            min_null_pred = min(min_null_pred, float(np.min(null_pred.predicted_expr)))
            null_pearsons.append(pearson_delta(null_pred.delta, true_delta))
            null_spearmans.append(spearman_rank(null_pred.delta, true_delta))

            cand_expr, _ = reconstruct_expression(
                response_text=resp_text,
                gene_names=gene_names,
                ctrl_expr=cell_vec,
                baseline=null_pred.predicted_expr,
                decoder=dec,
            )
            cand_delta = cand_expr - cell_vec
            cand_deltas.append(cand_delta)
            min_cand_pred = min(min_cand_pred, float(np.min(cand_expr)))
            cand_pearsons.append(pearson_delta(cand_delta, true_delta))
            cand_spearmans.append(spearman_rank(cand_delta, true_delta))

        centroid_ctrl = np.mean(ctrl_matrix, axis=0)
        centroid_null = null_model.predict(centroid_ctrl)
        mean_cand_delta = np.mean(np.stack(cand_deltas, axis=0), axis=0)
        centroid_residual = mean_cand_delta - centroid_null.delta
        expressed_idx = np.where(centroid_ctrl > 0.1)[0]
        perm_res = perm_ctrl.evaluate(
            ctrl_expr=centroid_ctrl,
            baseline_expr=centroid_null.predicted_expr,
            candidate_residual=centroid_residual,
            true_delta=true_delta,
            candidate_gene_indices=expressed_idx,
        )

        cohort_results[f"{cohort_key}/{dec_name}"] = {
            "n_cells": int(len(ctrl_matrix)),
            "cellgemma_pearson": float(np.mean(cand_pearsons)),
            "cellgemma_spearman": float(np.mean(cand_spearmans)),
            "delta_0_pearson": float(np.mean(null_pearsons)),
            "delta_0_spearman": float(np.mean(null_spearmans)),
            "residual_perm_p_value": float(perm_res.p_value),
            "min_cellgemma_expr": float(min_cand_pred),
            "min_delta_0_expr": float(min_null_pred),
            "non_negative": bool(min_cand_pred >= 0.0),
        }

    return cohort_results, stats


def main() -> int:
    t0 = time.perf_counter()
    cfg = load_config("configs/models.yaml")
    remote_entry = replace(
        cfg.models["cellgemma_remote_api"],
        api_base=MODAL_API_BASE,
        api_key_env=None,
        timeout_seconds=120.0,
    )
    cache = DiskResponseCache(cfg.cache.directory)
    client = RemoteCompletionsClient(remote_entry, cache=cache)

    hf_decoders = Path("data/hf_artifacts/decoders")
    cohort_dir = Path("data/cohorts")

    oscc = np.load(cohort_dir / "gse103322_oscc_pemt.npz", allow_pickle=False)
    oscc_genes = [str(g) for g in oscc["genes"]]
    pemt_expr = oscc["pemt_expr"].astype(np.float64)
    non_pemt_expr = oscc["non_pemt_expr"].astype(np.float64)
    true_oscc_delta = np.mean(non_pemt_expr, axis=0) - np.mean(pemt_expr, axis=0)

    oscc_res, oscc_stats = _run_cohort(
        client=client,
        ctrl_matrix=pemt_expr,
        true_delta=true_oscc_delta,
        gene_names=oscc_genes,
        perturbation_text="Reverse partial epithelial-to-mesenchymal transition (p-EMT) toward non-p-EMT epithelial state",
        cell_context="Oral squamous cell carcinoma (OSCC) malignant epithelial cell (GSE103322)",
        decoder_names=("tahoe", "sciplex"),
        cohort_key="oscc_pemt",
        hf_decoders=hf_decoders,
    )

    imm = np.load(cohort_dir / "gse164241_gingival_immune.npz", allow_pickle=False)
    imm_genes = [str(g) for g in imm["genes"]]
    healthy_expr = imm["healthy_expr"].astype(np.float64)
    perio_expr = imm["perio_expr"].astype(np.float64)
    true_imm_delta = np.mean(perio_expr, axis=0) - np.mean(healthy_expr, axis=0)

    imm_res, imm_stats = _run_cohort(
        client=client,
        ctrl_matrix=healthy_expr,
        true_delta=true_imm_delta,
        gene_names=imm_genes,
        perturbation_text="Severe periodontitis inflammatory microenvironment shift in gingival PTPRC+ leukocytes",
        cell_context="Human gingival PTPRC+ immune leukocyte (GSE164241)",
        decoder_names=("parse", "dong"),
        cohort_key="periodontitis_immune",
        hf_decoders=hf_decoders,
    )

    total_stats = {
        k: oscc_stats[k] + imm_stats[k]
        for k in oscc_stats
    }
    payload = {
        "model_id": "google/cellgemma-e4b",
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "api_stats": total_stats,
        "results": {**oscc_res, **imm_res},
    }

    out_path = Path("data/results/live_cellgemma_benchmark.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
