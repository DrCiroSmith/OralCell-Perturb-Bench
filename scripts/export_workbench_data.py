"""Export 110-cell, Top-100 DEG scatter, and OpenTargets context for the interactive workbench."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from oralcell_perturb.baselines import MeanShiftBaseline
from oralcell_perturb.cache import DiskResponseCache, compute_prompt_hash
from oralcell_perturb.config import load_config
from oralcell_perturb.decoder import ExpressionDecoder, parse_output_sentence, reconstruct_expression
from oralcell_perturb.metrics import pearson_delta
from oralcell_perturb.prompt import build_perturbation_prompt


def _fetch_opentargets() -> list[dict[str, str]]:
    """Query OpenTargets GraphQL API for oral pathology target context, with offline fallback."""
    # Hand-curated annotations. Only the OpenTargets API version is queried; rows are not live results.
    fallback = [
        {"gene": "MMP1", "disease": "HNSCC / OSCC (EFO_0000181)", "role": "Interstitial collagenase implicated in invasion at the tumour front", "tractability": "Small molecule / biologic (MMP inhibitors; clinical history mixed)"},
        {"gene": "CDH1", "disease": "HNSCC / OSCC (EFO_0000181)", "role": "E-cadherin; reduced expression accompanies partial EMT", "tractability": "Biomarker, not a direct drug target"},
        {"gene": "S100A8", "disease": "OSCC and periodontitis", "role": "Calprotectin subunit implicated in mucosal inflammation", "tractability": "Biomarker (TLR4 / RAGE ligand)"},
        {"gene": "CXCL13", "disease": "Periodontitis (EFO_0000649)", "role": "B-cell chemokine reported in gingival lesions; falls in this cohort's myeloid and T-cell target", "tractability": "Antibody against the chemokine or CXCR5 (preclinical)"},
        {"gene": "NLRP3", "disease": "Periodontitis (EFO_0000649)", "role": "Inflammasome sensor implicated in IL-1 beta release and bone loss", "tractability": "Small-molecule NLRP3 inhibitors (in trials outside periodontitis)"},
        {"gene": "NFKBIA", "disease": "Periodontitis (EFO_0000649)", "role": "NF-kappa-B feedback inhibitor in leukocytes", "tractability": "Pathway readout, not a direct drug target"},
        {"gene": "HLA-B", "disease": "Periodontitis (EFO_0000649)", "role": "MHC class I antigen presentation in inflamed gingiva", "tractability": "Not tractable as a drug target; genetic association only"},
    ]
    try:
        r = httpx.post(
            "https://api.platform.opentargets.org/api/v4/graphql",
            json={"query": "{ meta { apiVersion { x y z } } }"},
            timeout=5.0,
        )
        if r.status_code == 200:
            ver = r.json().get("data", {}).get("meta", {}).get("apiVersion", {})
            for row in fallback:
                row["source"] = f"curated; OpenTargets API reachable (v{ver.get('x', 24)}.{ver.get('y', 0)})"
            return fallback
    except Exception:
        pass
    for row in fallback:
        row["source"] = "curated; OpenTargets API not reached"
    return fallback


_LANDMARK_SET = {
    "MMP1", "CDH1", "EPCAM", "DSP", "KRT19", "KRT17", "KRT14", "KRT5", "S100A2",
    "S100A8", "S100A9", "SERPINE1", "SERPINE2", "SERPINB5", "LAMB3", "SNAI2", "VIM", "PLAU", "SULF1",
    "SLPI", "TLR4", "IL1B", "PTGS2", "HLA-A", "HLA-B", "HLA-C", "HLA-E", "HLA-DRA",
    "CD74", "B2M", "CXCL13", "CCL4", "MZB1", "IGKC", "NFKBIA", "NLRP3", "ISG15",
    "IFITM1", "IFITM2", "IFITM3", "IRF7", "FCER1G", "SOD2",
}


def _prioritize_genes(genes: list[str], limit: int = 24) -> list[str]:
    landmarks = [g for g in genes if g in _LANDMARK_SET]
    others = [g for g in genes if g not in _LANDMARK_SET]
    merged = list(dict.fromkeys(landmarks + others))
    return merged[:limit]


def main() -> int:
    cfg = load_config("configs/models.yaml")
    cache = DiskResponseCache(cfg.cache.directory)
    model_id = cfg.models["cellgemma_remote_api"].model_id
    gen_256 = {**cfg.models["cellgemma_remote_api"].generation, "max_tokens": 256}
    gen_1024 = dict(cfg.models["cellgemma_remote_api"].generation)
    hf_decoders = Path("data/hf_artifacts/decoders")

    cohorts_cfg = [
        ("oscc", "oscc_pemt", "gse103322_oscc_pemt.npz", "pemt_expr", "non_pemt_expr", None,
         "Reverse partial epithelial-to-mesenchymal transition (p-EMT) toward non-p-EMT epithelial state",
         "Oral squamous cell carcinoma (OSCC) malignant epithelial cell (GSE103322)",
         ("sciplex", "tahoe")),
        ("perio", "periodontitis_immune", "gse164241_gingival_immune.npz", "healthy_expr", "perio_expr", "healthy_donors",
         "Severe periodontitis inflammatory microenvironment shift in gingival PTPRC+ leukocytes",
         "Human gingival PTPRC+ immune leukocyte (GSE164241)",
         ("dong", "parse")),
    ]

    cells_out: dict[str, list[dict[str, Any]]] = {"oscc": [], "perio": []}
    scatter_out: dict[str, list[dict[str, Any]]] = {}
    donor_breakdown: dict[str, list[dict[str, Any]]] = {}
    amplitude: dict[str, dict[str, float]] = {}
    truth: dict[str, dict[str, float]] = {}
    concordance: dict[str, dict[str, Any]] = {}
    structure: dict[str, dict[str, Any]] = {}

    for c_short, c_key, npz_name, ctrl_k, case_k, donor_k, pert, ctx, decs in cohorts_cfg:
        npz = np.load(Path("data/cohorts") / npz_name, allow_pickle=False)
        genes = [str(g) for g in npz["genes"]]
        g2i = {g.upper(): i for i, g in enumerate(genes)}
        ctrl = npz[ctrl_k].astype(np.float64)
        case = npz[case_k].astype(np.float64)
        true_delta = np.mean(case, axis=0) - np.mean(ctrl, axis=0)
        donors = [str(d) for d in npz[donor_k]] if donor_k else [None] * len(ctrl)
        top100_idx = np.argsort(np.abs(true_delta))[-100:]
        top100_set = {genes[i].upper() for i in top100_idx}

        # Sample structure: who the input (control) and target (case) cells come from.
        ctrl_pref, case_pref = ctrl_k.replace("_expr", ""), case_k.replace("_expr", "")
        if donor_k:
            ctrl_units = donors
            case_units = [str(d) for d in npz[f"{case_pref}_donors"]]
            ctrl_lin = [str(x) for x in npz[f"{ctrl_pref}_lineages"]]
            case_lin = [str(x) for x in npz[f"{case_pref}_lineages"]]
        else:
            # GSE103322 cell IDs start with a tumour-sample prefix (for example HNSCC25_P...).
            ctrl_units = [str(x).split("_")[0].upper() for x in npz[f"{ctrl_pref}_cell_ids"]]
            case_units = [str(x).split("_")[0].upper() for x in npz[f"{case_pref}_cell_ids"]]
            ctrl_lin = case_lin = None
        structure[c_short] = {
            "unit": "donor" if donor_k else "tumour",
            "input_units": {u: ctrl_units.count(u) for u in sorted(set(ctrl_units))},
            "target_units": {u: case_units.count(u) for u in sorted(set(case_units))},
            "input_lineages": {k: ctrl_lin.count(k) for k in sorted(set(ctrl_lin))} if ctrl_lin else None,
            "target_lineages": {k: case_lin.count(k) for k in sorted(set(case_lin))} if case_lin else None,
        }
        truth[c_short] = {g: round(float(true_delta[g2i[g]]), 4) for g in sorted(_LANDMARK_SET) if g in g2i}
        # Sign agreement of every emitted token with the true biopsy delta (genes with zero true change excluded).
        conc = {"tokens": 0, "concordant": 0, "top100_tokens": 0, "top100_concordant": 0, "zero_truth_tokens": 0}

        texts: list[str] = []
        for idx, vec in enumerate(ctrl):
            p = build_perturbation_prompt({g: float(v) for g, v in zip(genes, vec) if v > 0.0}, pert, cell_context=ctx, top_k=1000)
            rec = cache.get(compute_prompt_hash(model_id, p, gen_256)) or cache.get(compute_prompt_hash(model_id, p, gen_1024))
            txt = rec["response"]["choices"][0]["text"]
            texts.append(txt)
            up, down = parse_output_sentence(txt, g2i)
            cell_ok = 0
            cell_tot = 0
            cell_zero = 0
            for sign, toks in ((1.0, up), (-1.0, down)):
                for g in toks:
                    tv = float(true_delta[g2i[g.upper()]])
                    if tv == 0.0:
                        conc["zero_truth_tokens"] += 1
                        cell_zero += 1
                        continue
                    ok = int(tv * sign > 0)
                    conc["tokens"] += 1
                    conc["concordant"] += ok
                    cell_tot += 1
                    cell_ok += ok
                    if g.upper() in top100_set:
                        conc["top100_tokens"] += 1
                        conc["top100_concordant"] += ok
            row: dict[str, Any] = {
                "idx": idx,
                "donor": donors[idx],
                "up": _prioritize_genes(up, 24),
                "down": _prioritize_genes(down, 24),
                "n_up": len(up),
                "n_down": len(down),
                "conc_ok": cell_ok,
                "conc_tot": cell_tot,
                "conc_zero_truth": cell_zero,
                "r_by_dec": {},
            }
            if ctrl_lin:
                row["lineage"] = ctrl_lin[idx]
            else:
                row["patient"] = ctrl_units[idx]
            cells_out[c_short].append(row)
        concordance[c_short] = conc

        for dec_name in decs:
            dec = ExpressionDecoder.from_directory(hf_decoders / dec_name)
            null_model = MeanShiftBaseline(dec.mean_delta_vector(genes))
            cg_deltas = []
            d0_deltas = []
            for idx, (vec, txt) in enumerate(zip(ctrl, texts)):
                n_pred = null_model.predict(vec)
                c_expr, _ = reconstruct_expression(txt, genes, vec, n_pred.predicted_expr, dec)
                cd = c_expr - vec
                cg_deltas.append(cd)
                d0_deltas.append(n_pred.delta)
                cells_out[c_short][idx]["r_by_dec"][dec_name] = {
                    "cg": round(pearson_delta(cd, true_delta), 4),
                    "d0": round(pearson_delta(n_pred.delta, true_delta), 4),
                }

            if donor_k:
                unique_donors = sorted({d for d in donors if d is not None})
                donor_rows = []
                for ud in unique_donors:
                    cg_vals = [cells_out[c_short][i]["r_by_dec"][dec_name]["cg"] for i, d in enumerate(donors) if d == ud]
                    d0_vals = [cells_out[c_short][i]["r_by_dec"][dec_name]["d0"] for i, d in enumerate(donors) if d == ud]
                    donor_rows.append({
                        "donor": ud,
                        "n_cells": len(cg_vals),
                        "cg_mean": round(float(np.mean(cg_vals)), 4),
                        "cg_sd": round(float(np.std(cg_vals, ddof=1)), 4),
                        "d0_mean": round(float(np.mean(d0_vals)), 4),
                        "d0_sd": round(float(np.std(d0_vals, ddof=1)), 4),
                        "cg_values": [round(float(v), 4) for v in cg_vals],
                        "d0_values": [round(float(v), 4) for v in d0_vals],
                    })
                donor_breakdown[f"{c_key}/{dec_name}"] = donor_rows

            mean_cg = np.mean(np.stack(cg_deltas, axis=0), axis=0)
            mean_d0 = np.mean(np.stack(d0_deltas, axis=0), axis=0)
            amplitude[f"{c_key}/{dec_name}"] = {
                "n_genes": len(genes),
                "true_abs_max": round(float(np.max(np.abs(true_delta))), 4),
                "cg_abs_max": round(float(np.max(np.abs(mean_cg))), 4),
                "d0_abs_max": round(float(np.max(np.abs(mean_d0))), 4),
                "true_abs_p99": round(float(np.percentile(np.abs(true_delta), 99)), 4),
                "cg_abs_p99": round(float(np.percentile(np.abs(mean_cg), 99)), 4),
            }
            scatter_out[f"{c_key}/{dec_name}"] = [
                {
                    "g": genes[gi],
                    "true": round(float(true_delta[gi]), 4),
                    "cg": round(float(mean_cg[gi]), 4),
                    "d0": round(float(mean_d0[gi]), 4),
                }
                for gi in top100_idx
            ]

    payload = {
        "cells": cells_out,
        "scatter_top100": scatter_out,
        "donor_breakdown": donor_breakdown,
        "amplitude": amplitude,
        "truth": truth,
        "concordance": concordance,
        "structure": structure,
        "opentargets": _fetch_opentargets(),
    }
    out_path = Path("data/results/workbench_payload.json")
    if out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
            if "stage1_gene_selection" in existing:
                payload["stage1_gene_selection"] = existing["stage1_gene_selection"]
        except Exception:
            pass
    out_path.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Exported {out_path} ({out_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
