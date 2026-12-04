"""Fetch and normalize real public human oral scRNA-seq cohorts from NCBI GEO."""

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
GSM5005048_BASE = (
    "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM5005nnn/GSM5005048/suppl"
)
GSM5005048_FILES = (
    "GSM5005048_GM136_barcodes.tsv.gz",
    "GSM5005048_GM136_genes.tsv.gz",
    "GSM5005048_GM136_matrix.mtx.gz",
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
        cell_ids = [c.strip().strip('"') for c in header[1:]]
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


def process_gse164241(
    raw_dir: Path,
    out_dir: Path,
    target_genes: list[str],
    max_cells: int = 50,
) -> Path:
    """Parse 10x Market Matrix for GSM5005048 (GM136 healthy gingiva) and extract leukocytes."""
    gene_to_idx = {g: i for i, g in enumerate(target_genes)}
    n_genes = len(target_genes)

    with gzip.open(raw_dir / "GSM5005048_GM136_barcodes.tsv.gz", "rt", encoding="utf-8") as fh:
        barcodes = [line.strip() for line in fh if line.strip()]
    n_cells = len(barcodes)

    row_to_target: dict[int, int] = {}
    with gzip.open(raw_dir / "GSM5005048_GM136_genes.tsv.gz", "rt", encoding="utf-8") as fh:
        for row_idx_1, line in enumerate(fh, start=1):
            parts = line.rstrip("\n").split("\t")
            sym = (parts[1] if len(parts) > 1 else parts[0]).strip().upper()
            if is_human_gene_symbol(sym) and sym in gene_to_idx:
                row_to_target[row_idx_1] = gene_to_idx[sym]

    counts = np.zeros((n_cells, n_genes), dtype=np.float32)
    cell_totals = np.zeros(n_cells, dtype=np.float64)

    with gzip.open(raw_dir / "GSM5005048_GM136_matrix.mtx.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("%"):
                continue
            dims = line.strip().split()
            if len(dims) == 3 and dims[0].isdigit() and dims[1].isdigit():
                # Header line: n_rows n_cols n_nnz
                break
        for line in fh:
            r_s, c_s, v_s = line.strip().split()
            r_1 = int(r_s)
            c_0 = int(c_s) - 1
            val = float(v_s)
            cell_totals[c_0] += val
            if r_1 in row_to_target:
                counts[c_0, row_to_target[r_1]] += val

    # Log1p-CP10k normalization
    safe_totals = np.maximum(cell_totals[:, None], 1.0)
    norm_expr = np.log1p(counts / safe_totals * 10000.0).astype(np.float32)

    ptprc_idx = gene_to_idx.get("PTPRC")
    immune_markers = [gene_to_idx[g] for g in ("PTPRC", "IL1B", "TNF", "CD3D", "CD14") if g in gene_to_idx]
    immune_scores = np.sum(norm_expr[:, immune_markers], axis=1)
    if ptprc_idx is not None:
        leukocytes = [i for i in range(n_cells) if norm_expr[i, ptprc_idx] > 0.0]
    else:
        leukocytes = [i for i in range(n_cells) if immune_scores[i] > 0.0]

    leukocytes.sort(key=lambda i: float(immune_scores[i]), reverse=True)
    sel = leukocytes[:max_cells]

    out_npz = out_dir / "gse164241_gingival_immune.npz"
    np.savez_compressed(
        out_npz,
        genes=np.array(target_genes),
        immune_expr=norm_expr[sel],
        cell_ids=np.array([barcodes[i] for i in sel]),
    )
    meta_out = {
        "accession": "GSE164241",
        "sample": "GSM5005048_GM136",
        "n_total_cells": n_cells,
        "n_leukocytes_ptprc_pos": len(leukocytes),
        "n_selected_cells": len(sel),
        "n_aligned_genes": n_genes,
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

    for fname in GSM5005048_FILES:
        _download_if_missing(f"{GSM5005048_BASE}/{fname}", raw_dir / fname)
    gse164241_npz = process_gse164241(raw_dir, out_dir, target_genes)

    manifest = {
        "raw/GSE103322_HNSCC_all_data.txt.gz": _sha256_file(gse103322_raw),
        "gse103322_oscc_pemt.npz": _sha256_file(gse103322_npz),
        "gse164241_gingival_immune.npz": _sha256_file(gse164241_npz),
    }
    for fname in GSM5005048_FILES:
        manifest[f"raw/{fname}"] = _sha256_file(raw_dir / fname)

    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    for k, info in sorted(manifest.items()):
        print(f"{info['bytes']:10d}  {info['sha256']}  {k}")


if __name__ == "__main__":
    main()
