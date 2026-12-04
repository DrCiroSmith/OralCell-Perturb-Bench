"""Fetch and normalize real multi-donor human oral scRNA-seq cohorts from NCBI GEO."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import httpx
import numpy as np

from oralcell_perturb.prompt import is_human_gene_symbol

GSE103322_URL = (
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE103nnn/GSE103322/suppl/"
    "GSE103322_HNSCC_all_data.txt.gz"
)

# Multi-donor GSE164241 Gingiva samples: 3 Healthy + 3 Severe Periodontitis
GSE164241_SAMPLES = (
    ("GSM5005048", "GM136", "Healthy", "genes.tsv.gz"),
    ("GSM5005049", "GM143", "Healthy", "genes.tsv.gz"),
    ("GSM5005051", "GM147", "Healthy", "features.tsv.gz"),
    ("GSM5005058", "PD134", "Periodontitis", "genes.tsv.gz"),
    ("GSM5005059", "PD153", "Periodontitis", "features.tsv.gz"),
    ("GSM5005060", "PD161", "Periodontitis", "features.tsv.gz"),
)


def _download_if_missing(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return
    with httpx.Client(follow_redirects=True, timeout=180.0) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                    fh.write(chunk)


def _sha256_file(path: Path) -> dict[str, object]:
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _load_cellgemma_gene_vocab(hf_dir: Path) -> list[str]:
    controls = json.loads((hf_dir / "controls_sample.json").read_text(encoding="utf-8"))
    return [g.upper() for g in controls["tahoe"]["genes"] if is_human_gene_symbol(g)]


def process_gse103322(
    raw_path: Path,
    out_dir: Path,
    target_genes: list[str],
    max_cells_per_group: int = 50,
) -> Path:
    """Parse Puram et al. GSE103322 OSCC matrix and extract p-EMT vs epithelial cells."""
    gene_to_idx = {g: i for i, g in enumerate(target_genes)}
    n_genes = len(target_genes)

    with gzip.open(raw_path, "rt", encoding="utf-8", errors="replace") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        cell_ids = [c.strip().strip("'\"") for c in header[1:]]
        n_cells = len(cell_ids)

        meta_rows: dict[str, list[str]] = {}
        expr_matrix = np.zeros((n_cells, n_genes), dtype=np.float32)

        for line in fh:
            parts = line.rstrip("\n").split("\t")
            row_name = parts[0].strip().strip("'\"")
            vals = parts[1:]
            if row_name in {
                "processed by Maxima enzyme",
                "Lymph node",
                "classified  as cancer cell",
                "classified as cancer cell",
                "classified as non-cancer cells",
                "non-cancer cell type",
            }:
                meta_rows[row_name] = [v.strip().strip("'\"") for v in vals]
                continue

            sym = row_name.upper()
            if not is_human_gene_symbol(sym) or sym not in gene_to_idx:
                continue
            g_idx = gene_to_idx[sym]
            expr_matrix[:, g_idx] = np.array([float(x) for x in vals], dtype=np.float32)

    cancer_key = (
        "classified  as cancer cell"
        if "classified  as cancer cell" in meta_rows
        else "classified as cancer cell"
    )
    cancer_flags = meta_rows.get(cancer_key, ["0"] * n_cells)
    non_cancer_types = meta_rows.get("non-cancer cell type", [""] * n_cells)

    pemt_cols = [gene_to_idx[g] for g in ("LAMB3", "SNAI2", "VIM", "SERPINE1") if g in gene_to_idx]
    cdh1_col = gene_to_idx.get("CDH1")

    pemt_scores = np.mean(expr_matrix[:, pemt_cols], axis=1)
    if cdh1_col is not None:
        pemt_scores = pemt_scores - expr_matrix[:, cdh1_col]

    malignant_idx = [i for i, flag in enumerate(cancer_flags) if flag == "1"]
    malignant_idx.sort(key=lambda i: float(pemt_scores[i]), reverse=True)
    pemt_sel = malignant_idx[:max_cells_per_group]

    epi_idx = [
        i
        for i, (flag, ctype) in enumerate(zip(cancer_flags, non_cancer_types))
        if flag == "0" and ("epi" in ctype.lower() or ctype == "0")
    ]
    if len(epi_idx) < max_cells_per_group:
        epi_idx = [i for i, flag in enumerate(cancer_flags) if flag == "0"]
    epi_idx.sort(key=lambda i: float(pemt_scores[i]))
    non_pemt_sel = epi_idx[:max_cells_per_group]

    out_npz = out_dir / "gse103322_oscc_pemt.npz"
    np.savez_compressed(
        out_npz,
        genes=np.array(target_genes),
        pemt_expr=expr_matrix[pemt_sel],
        non_pemt_expr=expr_matrix[non_pemt_sel],
        pemt_cell_ids=np.array([cell_ids[i] for i in pemt_sel]),
        non_pemt_cell_ids=np.array([cell_ids[i] for i in non_pemt_sel]),
    )
    meta_out = {
        "accession": "GSE103322",
        "n_total_cells": n_cells,
        "n_pemt_cells": len(pemt_sel),
        "n_non_pemt_cells": len(non_pemt_sel),
        "n_aligned_genes": n_genes,
        "mean_pemt_score_high": float(np.mean(pemt_scores[pemt_sel])),
        "mean_pemt_score_low": float(np.mean(pemt_scores[non_pemt_sel])),
    }
    (out_dir / "gse103322_metadata.json").write_text(
        json.dumps(meta_out, indent=2, sort_keys=True), encoding="utf-8"
    )
    return out_npz


def _load_10x_leukocytes(
    raw_dir: Path,
    gsm: str,
    title: str,
    genes_suffix: str,
    gene_to_idx: dict[str, int],
    n_genes: int,
    max_cells_per_donor: int = 20,
) -> tuple[np.ndarray, list[str], list[str], int, int]:
    prefix = f"{gsm}_{title}"
    with gzip.open(raw_dir / f"{prefix}_barcodes.tsv.gz", "rt", encoding="utf-8") as fh:
        barcodes = [line.strip() for line in fh if line.strip()]
    n_cells = len(barcodes)

    row_to_target: dict[int, int] = {}
    with gzip.open(raw_dir / f"{prefix}_{genes_suffix}", "rt", encoding="utf-8") as fh:
        for row_idx_1, line in enumerate(fh, start=1):
            parts = line.rstrip("\n").split("\t")
            sym = (parts[1] if len(parts) > 1 else parts[0]).strip().upper()
            if is_human_gene_symbol(sym) and sym in gene_to_idx:
                row_to_target[row_idx_1] = gene_to_idx[sym]

    counts = np.zeros((n_cells, n_genes), dtype=np.float32)
    cell_totals = np.zeros(n_cells, dtype=np.float64)

    with gzip.open(raw_dir / f"{prefix}_matrix.mtx.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("%"):
                continue
            dims = line.strip().split()
            if len(dims) == 3 and dims[0].isdigit() and dims[1].isdigit():
                break
        for line in fh:
            r_s, c_s, v_s = line.strip().split()
            r_1 = int(r_s)
            c_0 = int(c_s) - 1
            val = float(v_s)
            cell_totals[c_0] += val
            if r_1 in row_to_target:
                counts[c_0, row_to_target[r_1]] += val

    safe_totals = np.maximum(cell_totals[:, None], 1.0)
    norm_expr = np.log1p(counts / safe_totals * 10000.0).astype(np.float32)

    ptprc_idx = gene_to_idx.get("PTPRC")
    immune_markers = [
        gene_to_idx[g] for g in ("PTPRC", "IL1B", "TNF", "CD3D", "CD14") if g in gene_to_idx
    ]
    immune_scores = np.sum(norm_expr[:, immune_markers], axis=1)
    if ptprc_idx is not None:
        leukocytes = [i for i in range(n_cells) if norm_expr[i, ptprc_idx] > 0.0]
    else:
        leukocytes = [i for i in range(n_cells) if immune_scores[i] > 0.0]

    leukocytes.sort(key=lambda i: float(immune_scores[i]), reverse=True)
    sel = leukocytes[:max_cells_per_donor]

    myeloid_cols = [gene_to_idx[g] for g in ("CD14", "LYZ", "IL1B") if g in gene_to_idx]
    tcell_cols = [gene_to_idx[g] for g in ("CD3D", "CD3E", "TRAC") if g in gene_to_idx]
    lineages: list[str] = []
    for i in sel:
        m_score = float(np.mean(norm_expr[i, myeloid_cols])) if myeloid_cols else 0.0
        t_score = float(np.mean(norm_expr[i, tcell_cols])) if tcell_cols else 0.0
        lineages.append("myeloid" if m_score >= t_score else "t_cell")

    sel_ids = [f"{gsm}_{barcodes[i]}" for i in sel]
    return norm_expr[sel], sel_ids, lineages, n_cells, len(leukocytes)


def process_gse164241_multidonor(
    raw_dir: Path,
    out_dir: Path,
    target_genes: list[str],
    max_cells_per_donor: int = 20,
) -> Path:
    """Parse 3 Healthy + 3 Periodontitis GSE164241 gingival leukocyte donors."""
    gene_to_idx = {g: i for i, g in enumerate(target_genes)}
    n_genes = len(target_genes)

    healthy_exprs: list[np.ndarray] = []
    healthy_ids: list[str] = []
    healthy_donors: list[str] = []
    healthy_lineages: list[str] = []

    perio_exprs: list[np.ndarray] = []
    perio_ids: list[str] = []
    perio_donors: list[str] = []
    perio_lineages: list[str] = []

    donor_stats: dict[str, dict[str, object]] = {}

    for gsm, title, state, genes_suffix in GSE164241_SAMPLES:
        expr, cids, lineages, n_tot, n_leuk = _load_10x_leukocytes(
            raw_dir, gsm, title, genes_suffix, gene_to_idx, n_genes, max_cells_per_donor
        )
        donor_stats[gsm] = {
            "title": title,
            "disease_state": state,
            "n_total_cells": n_tot,
            "n_leukocytes_ptprc_pos": n_leuk,
            "n_selected": len(cids),
        }
        if state == "Healthy":
            healthy_exprs.append(expr)
            healthy_ids.extend(cids)
            healthy_donors.extend([gsm] * len(cids))
            healthy_lineages.extend(lineages)
        else:
            perio_exprs.append(expr)
            perio_ids.extend(cids)
            perio_donors.extend([gsm] * len(cids))
            perio_lineages.extend(lineages)

    h_mat = np.vstack(healthy_exprs)
    p_mat = np.vstack(perio_exprs)

    out_npz = out_dir / "gse164241_gingival_immune.npz"
    np.savez_compressed(
        out_npz,
        genes=np.array(target_genes),
        healthy_expr=h_mat,
        perio_expr=p_mat,
        healthy_cell_ids=np.array(healthy_ids),
        perio_cell_ids=np.array(perio_ids),
        healthy_donors=np.array(healthy_donors),
        perio_donors=np.array(perio_donors),
        healthy_lineages=np.array(healthy_lineages),
        perio_lineages=np.array(perio_lineages),
    )
    meta_out = {
        "accession": "GSE164241",
        "n_healthy_donors": 3,
        "n_periodontitis_donors": 3,
        "n_healthy_cells": len(healthy_ids),
        "n_periodontitis_cells": len(perio_ids),
        "n_aligned_genes": n_genes,
        "donors": donor_stats,
    }
    (out_dir / "gse164241_metadata.json").write_text(
        json.dumps(meta_out, indent=2, sort_keys=True), encoding="utf-8"
    )
    return out_npz


def main() -> None:
    hf_dir = Path("data/hf_artifacts")
    out_dir = Path("data/cohorts")
    raw_dir = out_dir / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    target_genes = _load_cellgemma_gene_vocab(hf_dir)

    gse103322_raw = raw_dir / "GSE103322_HNSCC_all_data.txt.gz"
    _download_if_missing(GSE103322_URL, gse103322_raw)
    gse103322_npz = process_gse103322(gse103322_raw, out_dir, target_genes)

    manifest: dict[str, dict[str, object]] = {
        "raw/GSE103322_HNSCC_all_data.txt.gz": _sha256_file(gse103322_raw),
        "gse103322_oscc_pemt.npz": _sha256_file(gse103322_npz),
    }

    for gsm, title, _, genes_suffix in GSE164241_SAMPLES:
        gsm_prefix = f"{gsm[:7]}nnn"
        base_url = f"https://ftp.ncbi.nlm.nih.gov/geo/samples/{gsm_prefix}/{gsm}/suppl"
        for suffix in ("barcodes.tsv.gz", genes_suffix, "matrix.mtx.gz"):
            fname = f"{gsm}_{title}_{suffix}"
            _download_if_missing(f"{base_url}/{fname}", raw_dir / fname)
            manifest[f"raw/{fname}"] = _sha256_file(raw_dir / fname)

    gse164241_npz = process_gse164241_multidonor(raw_dir, out_dir, target_genes)
    manifest["gse164241_gingival_immune.npz"] = _sha256_file(gse164241_npz)

    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    for k, info in sorted(manifest.items()):
        print(f"{info['bytes']:10d}  {info['sha256']}  {k}")


if __name__ == "__main__":
    main()
