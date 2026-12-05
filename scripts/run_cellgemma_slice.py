"""Checkpointed slice runner for Stage 1 (Kaggle 2x T4 bfloat16+eager) + Stage 2."""

from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time
from typing import Any
import uuid
from datetime import datetime, timezone

import numpy as np

from oralcell_perturb.api_client import RemoteCompletionsClient
from oralcell_perturb.baselines import MeanShiftBaseline, PermutedResidualNull
from oralcell_perturb.cache import DiskResponseCache
from oralcell_perturb.config import load_config
from oralcell_perturb.decoder import ExpressionDecoder, reconstruct_expression
from oralcell_perturb.metrics import pearson_delta, spearman_rank
from oralcell_perturb.prompt import build_perturbation_prompt

KAGGLE_API_BASE = "https://gravity-dawn-bloggers-violation.trycloudflare.com/v1"


def _make_client() -> RemoteCompletionsClient:
    cfg = load_config("configs/models.yaml")
    gen = dict(cfg.models["cellgemma_remote_api"].generation)
    gen["max_tokens"] = 256
    remote_entry = replace(
        cfg.models["cellgemma_remote_api"],
        api_base=KAGGLE_API_BASE,
        api_key_env=None,
        timeout_seconds=120.0,
        generation=gen,
    )
    cache = DiskResponseCache(cfg.cache.directory)
    return RemoteCompletionsClient(remote_entry, cache=cache)


def _cohort_prompts(cohort: str) -> tuple[np.ndarray, np.ndarray, list[str], list[str], np.ndarray | None]:
    cohort_dir = Path("data/cohorts")
    if cohort == "oscc":
        npz = np.load(cohort_dir / "gse103322_oscc_pemt.npz", allow_pickle=False)
        genes = [str(g) for g in npz["genes"]]
        ctrl = npz["pemt_expr"].astype(np.float64)
        case = npz["non_pemt_expr"].astype(np.float64)
        true_delta = np.mean(case, axis=0) - np.mean(ctrl, axis=0)
        pert = "Reverse partial epithelial-to-mesenchymal transition (p-EMT) toward non-p-EMT epithelial state"
        ctx = "Oral squamous cell carcinoma (OSCC) malignant epithelial cell (GSE103322)"
        donors = None
    else:
        npz = np.load(cohort_dir / "gse164241_gingival_immune.npz", allow_pickle=False)
        genes = [str(g) for g in npz["genes"]]
        ctrl = npz["healthy_expr"].astype(np.float64)
        case = npz["perio_expr"].astype(np.float64)
        true_delta = np.mean(case, axis=0) - np.mean(ctrl, axis=0)
        pert = "Severe periodontitis inflammatory microenvironment shift in gingival PTPRC+ leukocytes"
        ctx = "Human gingival PTPRC+ immune leukocyte (GSE164241)"
        donors = npz["healthy_donors"] if "healthy_donors" in npz else None

    prompts = []
    for vec in ctrl:
        expr_map = {g: float(v) for g, v in zip(genes, vec) if v > 0.0}
        prompts.append(build_perturbation_prompt(expr_map, pert, cell_context=ctx, top_k=1000))
    return ctrl, true_delta, genes, prompts, donors


def run_slice(cohort: str, start: int, end: int) -> None:
    client = _make_client()
    ctrl, _, _, prompts, _ = _cohort_prompts(cohort)
    end = min(end, len(prompts))
    latencies: list[float] = []
    cached_n = 0
    live_n = 0
    for idx in range(start, end):
        t0 = time.perf_counter()
        res = client.complete(prompts[idx])
        dt = time.perf_counter() - t0
        if res.cached:
            cached_n += 1
        else:
            live_n += 1
            latencies.append(dt)
    mean_lat = sum(latencies) / len(latencies) if latencies else 0.0
    print(
        f"[Slice {cohort} {start}:{end}] cached={cached_n}, live={live_n}, "
        f"total_in_slice={end - start}, mean_live_latency={mean_lat:.2f}s",
        flush=True,
    )


def _bootstrap_ci(vals: list[float], n_boot: int = 1000, seed: int = 42) -> list[float]:
    arr = np.asarray(vals, dtype=np.float64)
    rng = np.random.default_rng(seed)
    means = [float(np.mean(rng.choice(arr, size=len(arr), replace=True))) for _ in range(n_boot)]
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def finalize_all() -> None:
    client = _make_client()
    hf_decoders = Path("data/hf_artifacts/decoders")
    perm_ctrl = PermutedResidualNull(n_permutations=100, seed=42)

    stats = {"live_http_calls_made": 0, "cache_hits": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    results: dict[str, Any] = {}

    for cohort, cohort_key, dec_names in [
        ("oscc", "oscc_pemt", ("tahoe", "sciplex")),
        ("perio", "periodontitis_immune", ("parse", "dong")),
    ]:
        ctrl, true_delta, genes, prompts, donors = _cohort_prompts(cohort)
        top100_idx = np.argsort(np.abs(true_delta))[-100:]
        completions: list[str] = []
        for p in prompts:
            res = client.complete(p)
            completions.append(res.text)
            if res.cached:
                stats["cache_hits"] += 1
            else:
                stats["live_http_calls_made"] += 1
            u = res.raw_response.get("usage") or {}
            stats["prompt_tokens"] += int(u.get("prompt_tokens", 0))
            stats["completion_tokens"] += int(u.get("completion_tokens", 0))
            stats["total_tokens"] += int(u.get("total_tokens", 0))

        for dec_name in dec_names:
            dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
            mean_vec = dec.mean_delta_vector(genes)
            null_model = MeanShiftBaseline(mean_vec)

            cand_p, cand_s, null_p, null_s, mses, maes, concs = [], [], [], [], [], [], []
            cand_p_top100, null_p_top100 = [], []
            cand_deltas = []
            min_cand = float("inf")

            for vec, txt in zip(ctrl, completions):
                n_pred = null_model.predict(vec)
                null_p.append(pearson_delta(n_pred.delta, true_delta))
                null_s.append(spearman_rank(n_pred.delta, true_delta))

                c_expr, _ = reconstruct_expression(txt, genes, vec, n_pred.predicted_expr, dec)
                c_delta = c_expr - vec
                cand_deltas.append(c_delta)
                min_cand = min(min_cand, float(np.min(c_expr)))
                cand_p.append(pearson_delta(c_delta, true_delta))
                cand_s.append(spearman_rank(c_delta, true_delta))
                cand_p_top100.append(pearson_delta(c_delta[top100_idx], true_delta[top100_idx]))
                null_p_top100.append(pearson_delta(n_pred.delta[top100_idx], true_delta[top100_idx]))
                mses.append(float(np.mean((c_delta - true_delta) ** 2)))
                maes.append(float(np.mean(np.abs(c_delta - true_delta))))
                nz = np.abs(true_delta) > 1e-6
                concs.append(float(np.mean(np.sign(c_delta[nz]) == np.sign(true_delta[nz]))) if np.any(nz) else 0.0)

            centroid_ctrl = np.mean(ctrl, axis=0)
            centroid_null = null_model.predict(centroid_ctrl)
            mean_cand_delta = np.mean(np.stack(cand_deltas, axis=0), axis=0)
            perm_res = perm_ctrl.evaluate(
                ctrl_expr=centroid_ctrl,
                baseline_expr=centroid_null.predicted_expr,
                candidate_residual=mean_cand_delta - centroid_null.delta,
                true_delta=true_delta,
                candidate_gene_indices=np.where(centroid_ctrl > 0.1)[0],
            )

            donor_summary = None
            if donors is not None:
                unique_donors = sorted({str(d) for d in donors})
                donor_means = [
                    float(np.mean([cand_p[i] for i, d in enumerate(donors) if str(d) == ud]))
                    for ud in unique_donors
                ]
                donor_summary = {
                    "n_donors": len(unique_donors),
                    "donor_pearson_mean": float(np.mean(donor_means)),
                    "donor_pearson_min": float(np.min(donor_means)),
                    "donor_pearson_max": float(np.max(donor_means)),
                }

            results[f"{cohort_key}/{dec_name}"] = {
                "n_cells": int(len(ctrl)),
                "cellgemma_pearson_mean": float(np.mean(cand_p)),
                "cellgemma_pearson_sd": float(np.std(cand_p, ddof=1)),
                "cellgemma_pearson_ci95": _bootstrap_ci(cand_p),
                "cellgemma_top100_deg_pearson": float(np.mean(cand_p_top100)),
                "delta_0_top100_deg_pearson": float(np.mean(null_p_top100)),
                "donor_level": donor_summary,
                "cellgemma_spearman_mean": float(np.mean(cand_s)),
                "delta_0_pearson_mean": float(np.mean(null_p)),
                "delta_0_spearman_mean": float(np.mean(null_s)),
                "residual_perm_p_value": float(perm_res.p_value),
                "directional_concordance": float(np.mean(concs)),
                "mse": float(np.mean(mses)),
                "mae": float(np.mean(maes)),
                "min_predicted_expr": float(min_cand),
                "beats_delta_0_pearson": bool(np.mean(cand_p) > np.mean(null_p)),
                "beats_perm_null_p05": bool(perm_res.p_value < 0.05),
            }

    h = hashlib.sha256()
    for fn in ("gse103322_oscc_pemt.npz", "gse164241_gingival_immune.npz"):
        h.update((Path("data/cohorts") / fn).read_bytes())

    payload = {
        "run_id": str(uuid.uuid4()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "exact_model_id": "google/cellgemma-e4b",
        "precision": "bfloat16_eager",
        "max_completion_tokens": 256,
        "dataset_sha256": h.hexdigest(),
        "laptop_gpu_watts": 0,
        "api_stats": stats,
        "results": results,
    }
    out_path = Path("data/results/live_cellgemma_benchmark.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohort", choices=["oscc", "perio"])
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=10)
    ap.add_argument("--finalize", action="store_true")
    args = ap.parse_args()
    if args.finalize:
        finalize_all()
    elif args.cohort:
        run_slice(args.cohort, args.start, args.end)
    else:
        ap.error("Specify --cohort or --finalize")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
