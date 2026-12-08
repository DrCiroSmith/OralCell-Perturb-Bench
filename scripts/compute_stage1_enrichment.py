"""Stage 1 gene-selection enrichment from cached CellGemma responses (zero API, GPU, or network calls).

Question: ignoring sign and amplitude, did CellGemma pick genes that actually change in the biopsy?

For every input cell the prompt shows that cell's top 1000 expressed genes (its "pool"). CellGemma
emits signed tokens; the set of distinct emitted genes is its selection. Two statistics are scored
against the true biopsy change (target mean minus input mean, per gene):

1. Recall@100: the share of the 100 genes with the largest |true change| that the cell's selection
   contains, summed over cells.
2. Mean |true change| of the selected genes, averaged over cells.

Null: for each cell, draw the same number of genes from the same prompt-rank bins (100 ranks per bin)
of that cell's own pool. Genes selected from outside the pool are replaced by genes outside the pool
from the same cohort-wide expression bin (mean input expression, 20 quantile bins plus a zero bin).
This holds expression level fixed, so a model that only echoes highly expressed genes does not pass.
p = (k + 1) / (n + 1) with k the number of null draws at or above the observed value.

A gene-level contrast (each gene counted once: ever selected versus in some pool but never selected)
is reported as the Mann-Whitney AUC and the two medians. It is descriptive only: genes are co-regulated
and not independent observations, so no z score or p-value is exported. It is not expression-matched.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from oralcell_perturb.cache import DiskResponseCache, compute_prompt_hash
from oralcell_perturb.config import load_config
from oralcell_perturb.decoder import parse_output_sentence
from oralcell_perturb.metrics import mann_whitney_u, recall_at_k
from oralcell_perturb.prompt import build_perturbation_prompt, rank_top_genes

ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT / "data/results/live_cellgemma_benchmark.json"
PAYLOAD_PATH = ROOT / "data/results/workbench_payload.json"
KEY = "stage1_gene_selection"
N_PERM = 1000
SEED = 42
BIN = 100
TOP_K = 100
N_EXPR_BINS = 20

# Must match scripts/export_workbench_data.py and scripts/run_live_cellgemma_benchmark.py.
COHORTS = [
    ("oscc", "gse103322_oscc_pemt.npz", "pemt_expr", "non_pemt_expr",
     "Reverse partial epithelial-to-mesenchymal transition (p-EMT) toward non-p-EMT epithelial state",
     "Oral squamous cell carcinoma (OSCC) malignant epithelial cell (GSE103322)"),
    ("perio", "gse164241_gingival_immune.npz", "healthy_expr", "perio_expr",
     "Severe periodontitis inflammatory microenvironment shift in gingival PTPRC+ leukocytes",
     "Human gingival PTPRC+ immune leukocyte (GSE164241)"),
]


def _cohort(cache: DiskResponseCache, model_id: str, gens: list[dict[str, Any]], npz_name: str,
            ctrl_k: str, case_k: str, pert: str, ctx: str, rng: np.random.Generator) -> dict[str, Any]:
    npz = np.load(ROOT / "data/cohorts" / npz_name, allow_pickle=False)
    genes = [str(g) for g in npz["genes"]]
    g2i = {g.upper(): i for i, g in enumerate(genes)}
    ctrl = npz[ctrl_k].astype(np.float64)
    case = npz[case_k].astype(np.float64)
    abs_true = np.abs(np.mean(case, axis=0) - np.mean(ctrl, axis=0))
    top = np.zeros(len(genes), dtype=bool)
    top[np.argsort(abs_true, kind="mergesort")[-TOP_K:]] = True
    top_genes = [genes[i].upper() for i in np.flatnonzero(top)]
    # Cohort-wide expression bins for out-of-pool picks: 0 = never expressed, 1..N_EXPR_BINS = quantiles.
    gmean = ctrl.mean(axis=0)
    nz = gmean > 0
    edges = np.quantile(gmean[nz], np.linspace(0, 1, N_EXPR_BINS + 1)[1:-1])
    expr_bin = np.where(nz, np.searchsorted(edges, gmean, side="right") + 1, 0)

    cells = []
    for vec in ctrl:
        expr = {g: float(v) for g, v in zip(genes, vec) if v > 0.0}
        prompt = build_perturbation_prompt(expr, pert, cell_context=ctx, top_k=1000)
        rec = None
        for gen in gens:
            rec = cache.get(compute_prompt_hash(model_id, prompt, gen))
            if rec:
                break
        if rec is None:
            raise FileNotFoundError("Cached Stage 1 response missing; this script never calls the API.")
        up, down = parse_output_sentence(rec["response"]["choices"][0]["text"], g2i)
        emitted = list(dict.fromkeys(up + down))
        sel = np.array(sorted({g2i[g] for g in emitted}), dtype=np.int64)
        # PROTOCOL.md section 3 Recall@K, with K = every distinct gene the cell emitted.
        recall = recall_at_k(emitted, top_genes, k=len(emitted))
        pool = np.array([g2i[g.upper()] for g in rank_top_genes(expr, top_k=1000)], dtype=np.int64)
        rank_of = {int(gi): r for r, gi in enumerate(pool)}
        ranks = [rank_of[int(gi)] for gi in sel if int(gi) in rank_of]
        in_bins: dict[int, int] = {}
        for r in ranks:
            in_bins[r // BIN] = in_bins.get(r // BIN, 0) + 1
        n_out = int(sel.size) - len(ranks)
        outside = np.setdiff1d(np.arange(len(genes)), pool)
        out_bins: dict[int, int] = {}
        for gi in sel:
            if int(gi) not in rank_of:
                out_bins[int(expr_bin[gi])] = out_bins.get(int(expr_bin[gi]), 0) + 1
        out_pools = {b: outside[expr_bin[outside] == b] for b in out_bins}
        cells.append({"recall": recall, "sel": sel, "pool": pool, "ranks": ranks, "bins": in_bins, "n_out": n_out,
                      "out_bins": out_bins, "out_pools": out_pools})

    def stats(selections: list[np.ndarray]) -> tuple[int, float]:
        hits = sum(int(top[s].sum()) for s in selections)
        mean_abs = float(np.mean([abs_true[s].mean() if s.size else 0.0 for s in selections]))
        return hits, mean_abs

    obs_hits, obs_abs = stats([c["sel"] for c in cells])
    assert abs(obs_hits / TOP_K - sum(c["recall"] for c in cells)) < 1e-9, "recall_at_k disagrees with hit count"
    null_hits = np.empty(N_PERM, dtype=np.int64)
    null_abs = np.empty(N_PERM, dtype=np.float64)
    for i in range(N_PERM):
        draws = []
        for c in cells:
            parts = [rng.choice(c["pool"][b * BIN:(b + 1) * BIN], size=n, replace=False) for b, n in sorted(c["bins"].items())]
            parts += [rng.choice(c["out_pools"][b], size=n, replace=False) for b, n in sorted(c["out_bins"].items())]
            draws.append(np.concatenate(parts) if parts else np.array([], dtype=np.int64))
        null_hits[i], null_abs[i] = stats(draws)

    n_cells = len(cells)
    n_sel = [int(c["sel"].size) for c in cells]
    n_in = [int(c["sel"].size - c["n_out"]) for c in cells]
    ever = np.zeros(len(genes), dtype=bool)
    in_any_pool = np.zeros(len(genes), dtype=bool)
    for c in cells:
        ever[c["sel"]] = True
        in_any_pool[c["pool"]] = True
    never = in_any_pool & ~ever
    mw = mann_whitney_u(abs_true[ever], abs_true[never])
    in_pool_ranks = [r for c in cells for r in c["ranks"]]

    return {
        "n_cells": n_cells,
        "n_genes": len(genes),
        "selected_per_cell_mean": round(float(np.mean(n_sel)), 2),
        "selected_in_prompt_share": round(sum(n_in) / sum(n_sel), 4),
        "selected_never_expressed_share": round(sum(int(np.sum(expr_bin[c["sel"]] == 0)) for c in cells) / sum(n_sel), 4),
        "selected_prompt_rank_median": int(np.median(in_pool_ranks)) + 1,
        "recall_at_100": {
            "observed_mean": round(float(np.mean([c["recall"] for c in cells])), 4),
            "null_mean": round(float(null_hits.mean()) / (TOP_K * n_cells), 4),
            "enrichment": round(obs_hits / float(null_hits.mean()), 2),
            "null_at_or_above": int(np.sum(null_hits >= obs_hits)),
            "perm_p": round(float((np.sum(null_hits >= obs_hits) + 1) / (N_PERM + 1)), 4),
            "top100_ever_selected": int(np.sum(ever & top)),
        },
        "mean_abs_true_delta": {
            "observed": round(obs_abs, 4),
            "null_mean": round(float(null_abs.mean()), 4),
            "ratio": round(obs_abs / float(null_abs.mean()), 2),
            "perm_p": round(float((np.sum(null_abs >= obs_abs) + 1) / (N_PERM + 1)), 4),
        },
        "gene_level_mann_whitney": {
            "n_selected_genes": int(ever.sum()),
            "n_unselected_pool_genes": int(never.sum()),
            "median_abs_delta_selected": round(float(np.median(abs_true[ever])), 4),
            "median_abs_delta_unselected": round(float(np.median(abs_true[never])), 4),
            "auc": round(mw["auc"], 4),
            "note": ("Descriptive only: genes are co-regulated and not independent observations, "
                     "so no p-value is reported. Not expression-matched."),
        },
    }


def main() -> int:
    cfg = load_config(ROOT / "configs/models.yaml")
    cache = DiskResponseCache(ROOT / cfg.cache.directory)
    model = cfg.models["cellgemma_remote_api"]
    gens = [{**model.generation, "max_tokens": 256}, dict(model.generation)]
    rng = np.random.default_rng(SEED)
    source = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    source.pop(KEY, None)
    out: dict[str, Any] = {
        "source_run_id": source["run_id"],
        "source_dataset_sha256": source["dataset_sha256"],
        "model_id": model.model_id,
        "n_permutations": N_PERM,
        "seed": SEED,
        "rank_bin_size": BIN,
        "top_k": TOP_K,
        "live_http_calls": 0,
        "expr_bins": N_EXPR_BINS,
        "null": ("per cell, in-prompt picks are redrawn from the same 100-rank bins of that cell's prompt pool; "
                 "out-of-prompt picks are redrawn from out-of-prompt genes in the same cohort-wide expression bin"),
        "cohorts": {},
    }
    for short, npz_name, ctrl_k, case_k, pert, ctx in COHORTS:
        out["cohorts"][short] = _cohort(cache, model.model_id, gens, npz_name, ctrl_k, case_k, pert, ctx, rng)
    # Additive export: the live run's own fields are left untouched.
    live = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    live[KEY] = out
    RESULTS_PATH.write_text(json.dumps(live, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    payload = json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))
    payload[KEY] = out
    PAYLOAD_PATH.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
