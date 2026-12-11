"""Single-source-of-truth generator for OralCell-Perturb-Bench SVG figures, README.md, and docs/index.html.

Every number rendered here is read from data/results/live_cellgemma_benchmark.json and
data/results/workbench_payload.json (Stage 1 gene selection lives under their stage1_gene_selection key). No model, GPU, or network call is made at build time.
The interactive studio markup lives in scripts/studio_template.html; this script only
computes derived values and injects them.
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT / "data/results/live_cellgemma_benchmark.json"
PAYLOAD_PATH = ROOT / "data/results/workbench_payload.json"
TEMPLATE_PATH = ROOT / "scripts/studio_template.html"
REPO_URL = "https://github.com/DrCiroSmith/OralCell-Perturb-Bench"
PAGES_URL = "https://drcirosmith.github.io/OralCell-Perturb-Bench/"

SETUPS = [
    ("oscc_pemt/sciplex", "GSE103322 OSCC p-EMT", "OSCC", "sciplex"),
    ("oscc_pemt/tahoe", "GSE103322 OSCC p-EMT", "OSCC", "tahoe"),
    ("periodontitis_immune/dong", "GSE164241 Periodontitis", "Perio", "dong"),
    ("periodontitis_immune/parse", "GSE164241 Periodontitis", "Perio", "parse"),
]

SANS = "Inter, system-ui, -apple-system, Segoe UI, sans-serif"
MONO = "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"

# Static palettes for the standalone README figures. The live studio uses CSS variables instead.
PALETTES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#F6F5F1", "panel": "#FFFFFF", "surface": "#F1EFE9", "line": "#E2DFD6",
        "ink": "#0F172A", "ink2": "#334155", "muted": "#64748B", "accent": "#0D9488",
        "accent2": "#10B981", "warn": "#D97706", "danger": "#E11D48", "slate": "#94A3B8",
        "epi": "#EBD9CD", "epi2": "#D8B8A5", "stroma": "#F6ECE7", "tooth": "#F4EFE3",
        "toothline": "#C8BCA2", "onaccent": "#FFFFFF",
    },
    "dark": {
        "bg": "#0B111E", "panel": "#111A2E", "surface": "#16213A", "line": "#24324D",
        "ink": "#E8EDF5", "ink2": "#C3CCDA", "muted": "#8C9AB0", "accent": "#14B8A6",
        "accent2": "#10B981", "warn": "#F59E0B", "danger": "#F43F5E", "slate": "#64748B",
        "epi": "#3B3040", "epi2": "#54424F", "stroma": "#1F1B2B", "tooth": "#2A3245",
        "toothline": "#5B6680", "onaccent": "#04201D",
    },
}

CSS_PALETTE = {
    k: f"var(--sx-{k})" for k in PALETTES["light"]
}


# --------------------------------------------------------------------------------------
# Derived, data-driven values
# --------------------------------------------------------------------------------------

N_MARKERS = 8  # most frequently emitted landmark genes shown per cohort


def _fmt_ratio(x: float) -> str:
    return f"{x:.1f}x" if x < 100 else f"{x:.0f}x"


def _pct(a: int, b: int) -> str:
    return f"{100.0 * a / b:.0f}%"


def _bootstrap_ci(vals: list[float], n_boot: int = 1000, seed: int = 0) -> tuple[float, float]:
    """Cell-level percentile bootstrap of the mean (deterministic seed, computed at build time)."""
    rng = random.Random(seed)
    n = len(vals)
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def _marker_rows(cells: list[dict[str, Any]], truth: dict[str, float]) -> list[dict[str, Any]]:
    """Landmark genes ranked by how often CellGemma emits them, scored against the true biopsy sign."""
    rows = []
    for g, tv in truth.items():
        n_up = sum(1 for c in cells if g in c["up"])
        n_dn = sum(1 for c in cells if g in c["down"])
        if n_up + n_dn == 0:
            continue
        conc = n_up if tv > 0 else n_dn if tv < 0 else 0
        rows.append({"gene": g, "true": tv, "up": n_up, "down": n_dn, "emitted": n_up + n_dn,
                     "concordant": conc, "of": len(cells)})
    rows.sort(key=lambda r: (-r["emitted"], r["gene"]))
    return rows[:N_MARKERS]


def compute_derived(data: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    res = data["results"]
    cfg = yaml.safe_load((ROOT / "configs/models.yaml").read_text(encoding="utf-8"))
    n_perm = int(cfg["models"]["permuted_null_control"]["n_permutations"])
    p_vals = [res[k]["residual_perm_p_value"] for k, *_ in SETUPS]
    # Exact permutation p = (k + 1) / (n + 1): recover k, the number of nulls at or above observed.
    k_exceed = [round(p * (n_perm + 1) - 1) for p in p_vals]
    beaten = [n_perm - k for k in k_exceed]

    margins = {k: res[k]["cellgemma_pearson_mean"] - res[k]["delta_0_pearson_mean"] for k, *_ in SETUPS}
    wins = [k for k in margins if res[k]["beats_delta_0_pearson"]]
    losses = [k for k in margins if not res[k]["beats_delta_0_pearson"]]
    win_margins = [margins[k] for k in wins]

    amp = payload["amplitude"]
    peak_ratio = {k: amp[k]["true_abs_max"] / amp[k]["cg_abs_max"] for k in amp}
    p99_ratio = {k: amp[k]["true_abs_p99"] / amp[k]["cg_abs_p99"] for k in amp}
    headline_amp_key = "oscc_pemt/tahoe"

    cells = payload["cells"]
    recurrence = {cohort: _marker_rows(cells[cohort], payload["truth"][cohort]) for cohort in ("oscc", "perio")}
    conc = payload["concordance"]
    cohort_of = {"oscc_pemt": "oscc", "periodontitis_immune": "perio"}
    cell_wins: dict[str, int] = {}
    d0_ci: dict[str, list[float]] = {}
    for k, *_ in SETUPS:
        coh, dec = k.split("/")
        rr = [c["r_by_dec"][dec] for c in cells[cohort_of[coh]]]
        cell_wins[k] = sum(1 for r in rr if r["cg"] > r["d0"])
        d0_ci[k] = [round(v, 4) for v in _bootstrap_ci([r["d0"] for r in rr])]
    st = payload["structure"]
    oscc_in = st["oscc"]["input_units"]
    oscc_top_unit, oscc_top_n = max(oscc_in.items(), key=lambda kv: kv[1])
    oscc_tg = st["oscc"]["target_units"]
    oscc_tg_top_unit, oscc_tg_top_n = max(oscc_tg.items(), key=lambda kv: kv[1])
    all_cell_r = [r["cg"] for coh in ("oscc", "perio") for c in cells[coh] for r in c["r_by_dec"].values()]
    dong_rows = payload["donor_breakdown"]["periodontitis_immune/dong"]
    dong_donor_wins = sum(1 for row in dong_rows
                          if sum(row["cg_values"]) / len(row["cg_values"]) > sum(row["d0_values"]) / len(row["d0_values"]))

    cg_means = [res[k]["cellgemma_pearson_mean"] for k, *_ in SETUPS]
    n_genes = {amp[k]["n_genes"] for k in amp}
    assert len(n_genes) == 1, "Gene universe differs across setups"
    n_oscc = len(cells["oscc"])
    n_perio = len(cells["perio"])
    perio_donors = sorted({c["donor"] for c in cells["perio"] if c["donor"]})

    s1 = data["stage1_gene_selection"]
    assert payload.get("stage1_gene_selection") == s1, "Stage 1 block differs between the two results files"
    assert s1["source_run_id"] == data["run_id"], "Stage 1 enrichment was computed from a different run"
    s1d: dict[str, Any] = {"s1_n_perm": s1["n_permutations"], "s1_top_k": s1["top_k"]}
    for coh, c in s1["cohorts"].items():
        rc, ab, mw = c["recall_at_100"], c["mean_abs_true_delta"], c["gene_level_mann_whitney"]
        s1d.update({
            f"s1_{coh}_recall": f"{rc['observed_mean'] * 100:.1f}%",
            f"s1_{coh}_recall_null": f"{rc['null_mean'] * 100:.1f}%",
            f"s1_{coh}_enrich": f"{rc['enrichment']:.1f}x",
            f"s1_{coh}_p": f"{rc['perm_p']:.3f}",
            f"s1_{coh}_beaten": s1["n_permutations"] - rc["null_at_or_above"],
            f"s1_{coh}_ever": rc["top100_ever_selected"],
            f"s1_{coh}_abs": f"{ab['observed']:.3f}",
            f"s1_{coh}_abs_null": f"{ab['null_mean']:.3f}",
            f"s1_{coh}_abs_ratio": f"{ab['ratio']:.2f}x",
            f"s1_{coh}_abs_p": f"{ab['perm_p']:.3f}",
            f"s1_{coh}_in_prompt": f"{c['selected_in_prompt_share'] * 100:.0f}%",
            f"s1_{coh}_never": f"{c['selected_never_expressed_share'] * 100:.1f}%",
            f"s1_{coh}_rank_med": str(c["selected_prompt_rank_median"]),
            f"s1_{coh}_per_cell": f"{c['selected_per_cell_mean']:.0f}",
            f"s1_{coh}_mw_auc": f"{mw['auc']:.2f}",
            f"s1_{coh}_mw_sel": f"{mw['median_abs_delta_selected']:.3f}",
            f"s1_{coh}_mw_unsel": f"{mw['median_abs_delta_unselected']:.3f}",
            f"s1_{coh}_mw_nsel": f"{mw['n_selected_genes']:,}",
            f"s1_{coh}_mw_nunsel": f"{mw['n_unselected_pool_genes']:,}",
        })

    return {
        **s1d,
        "n_perm": n_perm,
        "perm_p": f"{p_vals[0]:.4f}",
        "perm_p_all_equal": len(set(p_vals)) == 1,
        "perm_beaten": min(beaten),
        "n_setups_pass_perm": sum(1 for k, *_ in SETUPS if res[k]["beats_perm_null_p05"]),
        "n_setups_beat_d0": len(wins),
        "loss_keys": losses,
        "win_margin_min": f"{min(win_margins):.4f}",
        "win_margin_max": f"{max(win_margins):.4f}",
        "r_min": f"{min(cg_means):.4f}",
        "r_max": f"{max(cg_means):.4f}",
        "r2_max": f"{max(cg_means) ** 2:.4f}",
        "parse_cg": f"{res['periodontitis_immune/parse']['cellgemma_pearson_mean']:.4f}",
        "parse_d0": f"{res['periodontitis_immune/parse']['delta_0_pearson_mean']:.4f}",
        "amp_true": f"{amp[headline_amp_key]['true_abs_max']:.2f}",
        "amp_cg": f"{amp[headline_amp_key]['cg_abs_max']:.3f}",
        "amp_ratio": _fmt_ratio(peak_ratio[headline_amp_key]),
        "amp_peak_min": _fmt_ratio(min(peak_ratio.values())),
        "amp_peak_max": _fmt_ratio(max(peak_ratio.values())),
        "amp_p99_min": _fmt_ratio(min(p99_ratio.values())),
        "amp_p99_max": _fmt_ratio(max(p99_ratio.values())),
        "peak_ratio": {k: round(v, 1) for k, v in peak_ratio.items()},
        "p99_ratio": {k: round(v, 1) for k, v in p99_ratio.items()},
        "n_genes": f"{n_genes.pop():,}",
        "n_cells": n_oscc + n_perio,
        "n_oscc": n_oscc,
        "n_perio": n_perio,
        "perio_donors": perio_donors,
        "tokens": f"{data['api_stats']['total_tokens']:,}",
        "cache_hits": data["api_stats"]["cache_hits"],
        "live_calls": data["api_stats"]["live_http_calls_made"],
        "gpu_watts": data["laptop_gpu_watts"],
        "recurrence": recurrence,
        "cell_wins": cell_wins,
        "parse_wins": cell_wins["periodontitis_immune/parse"],
        "d0_ci": d0_ci,
        "conc_oscc": _pct(conc["oscc"]["concordant"], conc["oscc"]["tokens"]),
        "conc_perio": _pct(conc["perio"]["concordant"], conc["perio"]["tokens"]),
        "conc_oscc_pct1": f"{100.0 * conc['oscc']['concordant'] / conc['oscc']['tokens']:.1f}%",
        "conc_perio_pct1": f"{100.0 * conc['perio']['concordant'] / conc['perio']['tokens']:.1f}%",
        "conc_oscc_zero": f"{conc['oscc']['zero_truth_tokens']:,}",
        "conc_perio_zero": f"{conc['perio']['zero_truth_tokens']:,}",
        "conc_oscc_top": _pct(conc["oscc"]["top100_concordant"], conc["oscc"]["top100_tokens"]),
        "conc_perio_top": _pct(conc["perio"]["top100_concordant"], conc["perio"]["top100_tokens"]),
        "conc_oscc_n": f"{conc['oscc']['concordant']:,} of {conc['oscc']['tokens']:,}",
        "conc_perio_n": f"{conc['perio']['concordant']:,} of {conc['perio']['tokens']:,}",
        "perio_target_donors": sorted(st["perio"]["target_units"]),
        "perio_in_t": st["perio"]["input_lineages"]["t_cell"],
        "perio_in_my": st["perio"]["input_lineages"]["myeloid"],
        "perio_tg_t": st["perio"]["target_lineages"]["t_cell"],
        "perio_tg_my": st["perio"]["target_lineages"]["myeloid"],
        "oscc_n_units": len(oscc_in),
        "oscc_n_target_units": len(st["oscc"]["target_units"]),
        "oscc_top_unit": oscc_top_unit,
        "oscc_top_n": oscc_top_n,
        "oscc_tg_top_unit": oscc_tg_top_unit,
        "oscc_tg_top_n": oscc_tg_top_n,
        "oscc_top_unit_tg_n": oscc_tg.get(oscc_top_unit, 0),
        "n_oscc_target": sum(oscc_tg.values()),
        "cell_r_min": f"{min(all_cell_r):.4f}",
        "cell_r_max": f"{max(all_cell_r):.4f}",
        "dong_donor_wins": dong_donor_wins,
        "dir_conc_max": f"{max(res[k]['directional_concordance'] for k, *_ in SETUPS):.3f}",
    }


# --------------------------------------------------------------------------------------
# Shared five-stage schematic (used by the studio hero and both README figures)
# --------------------------------------------------------------------------------------

def _t(x: float, y: float, s: str, p: dict[str, str], *, size: float = 11, weight: int = 500,
       fill: str = "ink", mono: bool = False, anchor: str = "start", cls: str = "") -> str:
    fam = MONO if mono else SANS
    c = f' class="{cls}"' if cls else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
            f'fill="{p[fill]}" text-anchor="{anchor}"{c}>{s}</text>')


def schematic_svg(p: dict[str, str], d: dict[str, Any], *, x0: float = 0, y0: float = 0,
                  interactive: bool = False) -> str:
    """Five-stage physical workflow. Geometry lives in a 1200 x 280 box translated by (x0, y0)."""
    out: list[str] = [f'<g transform="translate({x0},{y0})">']
    titles = [
        ("Biopsy", "Oral tissue biopsy", "tumour front | periodontal pocket"),
        ("Sequence", "Single-cell RNA sequencing", f"{d['n_genes']} genes per cell"),
        ("Predict", "CellGemma lists genes", "expected UP or DOWN"),
        ("Size", "Decoder estimates change", "4 decoders, lab-grown cells"),
        ("Check", "Beats simple controls?", f"baseline + {d['n_perm']} shuffles"),
    ]
    for i, (short, cap1, cap2) in enumerate(titles):
        ox = 24 + i * 234
        attrs = f' class="stage-col" data-stage="{i}" tabindex="0" role="button" aria-label="Stage {i + 1}: {cap1}"' if interactive else ""
        out.append(f"<g{attrs}>")
        out.append(f'<rect class="stage-hit" x="{ox - 6}" y="6" width="228" height="268" rx="14" fill="transparent"/>')
        out.append(f'<circle cx="{ox + 11}" cy="30" r="11" fill="{p["accent"]}"/>')
        out.append(_t(ox + 11, 34, str(i + 1), p, size=12, weight=700, fill="onaccent", anchor="middle", mono=True))
        out.append(_t(ox + 30, 35, short, p, size=15, weight=650))
        out.append(f'<rect class="stage-panel" x="{ox}" y="52" width="216" height="168" rx="10" fill="{p["surface"]}" stroke="{p["line"]}"/>')
        out.append(_STAGE_ART[i](ox, p, d))
        out.append(_t(ox + 2, 244, cap1, p, size=12.5, weight=600, fill="ink2"))
        out.append(_t(ox + 2, 262, cap2, p, size=11, fill="muted", mono=True))
        out.append("</g>")
        if i < 4:
            ax = ox + 219
            out.append(f'<path d="M{ax} 136 L{ax + 10} 136 M{ax + 6} 131 L{ax + 11} 136 L{ax + 6} 141" '
                       f'stroke="{p["muted"]}" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    out.append("</g>")
    return "\n".join(out)


def _art_tissue(ox: float, p: dict[str, str], d: dict[str, Any]) -> str:
    s: list[str] = []
    clip = f"clip-tissue-{int(ox)}"
    s.append(f'<clipPath id="{clip}"><rect x="{ox}" y="52" width="216" height="168" rx="10"/></clipPath>')
    s.append(f'<g clip-path="url(#{clip})">')
    # Stroma background
    s.append(f'<rect x="{ox}" y="52" width="216" height="168" fill="{p["stroma"]}"/>')
    # Stratified epithelium with rete ridges (OSCC side, x 0..140)
    wave = (f"M{ox} 52 L{ox + 142} 52 L{ox + 142} 104 "
            f"C{ox + 128} 104 {ox + 126} 132 {ox + 114} 132 C{ox + 102} 132 {ox + 100} 108 {ox + 88} 108 "
            f"C{ox + 76} 108 {ox + 72} 138 {ox + 60} 138 C{ox + 48} 138 {ox + 44} 110 {ox + 32} 110 "
            f"C{ox + 20} 110 {ox + 16} 128 {ox} 128 Z")
    s.append(f'<path d="{wave}" fill="{p["epi"]}"/>')
    s.append(f'<rect x="{ox}" y="52" width="142" height="9" fill="{p["epi2"]}"/>')
    for r in range(4):
        for c in range(9):
            cx = ox + 10 + c * 15 + (7 if r % 2 else 0)
            cy = 70 + r * 11
            if cx < ox + 138:
                s.append(f'<circle cx="{cx}" cy="{cy}" r="2.1" fill="{p["epi2"]}"/>')
    bm = (f"M{ox + 142} 106 C{ox + 128} 106 {ox + 126} 134 {ox + 114} 134 C{ox + 102} 134 {ox + 100} 110 {ox + 88} 110 "
          f"C{ox + 76} 110 {ox + 72} 140 {ox + 60} 140 C{ox + 48} 140 {ox + 44} 112 {ox + 32} 112 C{ox + 20} 112 {ox + 16} 130 {ox} 130")
    s.append(f'<path d="{bm}" fill="none" stroke="{p["warn"]}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    # Invading tumour nests breaching the basement membrane
    for (cx, cy, rx, ry) in [(60, 158, 17, 11), (96, 176, 12, 9), (38, 190, 10, 8), (82, 140, 9, 12)]:
        s.append(f'<ellipse cx="{ox + cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{p["epi2"]}" stroke="{p["ink2"]}" stroke-width="1.2"/>')
        s.append(f'<circle cx="{ox + cx - 3}" cy="{cy - 1}" r="2" fill="{p["ink2"]}" fill-opacity="0.7"/>')
        s.append(f'<circle cx="{ox + cx + 4}" cy="{cy + 2}" r="1.6" fill="{p["ink2"]}" fill-opacity="0.7"/>')
    # Periodontal pocket: tooth root and inflamed gingiva (x 146..216)
    s.append(f'<path d="M{ox + 176} 52 L{ox + 216} 52 L{ox + 216} 220 L{ox + 194} 220 C{ox + 190} 180 {ox + 184} 120 {ox + 176} 52 Z" '
             f'fill="{p["tooth"]}" stroke="{p["toothline"]}" stroke-width="1.2"/>')
    s.append(f'<path d="M{ox + 146} 70 C{ox + 160} 70 {ox + 168} 84 {ox + 172} 100 L{ox + 180} 132 '
             f'C{ox + 170} 132 {ox + 166} 116 {ox + 164} 104 L{ox + 146} 104 Z" fill="{p["epi"]}"/>')
    s.append(f'<path d="M{ox + 172} 100 L{ox + 180} 132" stroke="{p["warn"]}" stroke-width="1.4" stroke-dasharray="2 2"/>')
    for (cx, cy, col) in [(152, 118, "ink2"), (160, 134, "slate"), (150, 150, "ink2"), (166, 152, "slate"),
                          (156, 170, "ink2"), (170, 176, "slate"), (152, 192, "ink2"), (166, 200, "slate")]:
        s.append(f'<circle cx="{ox + cx}" cy="{cy}" r="3.4" fill="{p[col]}"/>')
    s.append("</g>")
    return "\n".join(s)


def _art_droplet(ox: float, p: dict[str, str], d: dict[str, Any]) -> str:
    s: list[str] = []
    s.append(f'<line x1="{ox + 8}" y1="70" x2="{ox + 208}" y2="70" stroke="{p["muted"]}" stroke-width="1.2"/>')
    s.append(f'<line x1="{ox + 8}" y1="116" x2="{ox + 208}" y2="116" stroke="{p["muted"]}" stroke-width="1.2"/>')
    for j, cx in enumerate((32, 72, 112, 152, 190)):
        s.append(f'<circle cx="{ox + cx}" cy="93" r="17" fill="{p["panel"]}" stroke="{p["accent"]}" stroke-width="1.3"/>')
        if j != 3:
            s.append(f'<circle cx="{ox + cx - 5}" cy="91" r="6.5" fill="{p["epi"]}" stroke="{p["epi2"]}"/>')
            s.append(f'<circle cx="{ox + cx - 5}" cy="91" r="2.4" fill="{p["epi2"]}"/>')
        s.append(f'<circle cx="{ox + cx + 7}" cy="97" r="4.2" fill="{p["accent"]}"/>')
        s.append(f'<path d="M{ox + cx + 5} 95 L{ox + cx + 9} 99 M{ox + cx + 7} 94 L{ox + cx + 10} 97" stroke="{p["onaccent"]}" stroke-width="0.9"/>')
    # Count matrix (cells x genes); intensities are a fixed decorative pattern, not data.
    for r in range(7):
        for c in range(16):
            v = ((r * 7 + c * 13) % 11) / 10.0
            op = 0.10 + 0.75 * v
            s.append(f'<rect x="{ox + 14 + c * 12}" y="{132 + r * 11}" width="10" height="9" rx="1.5" fill="{p["accent"]}" fill-opacity="{op:.2f}"/>')
    return "\n".join(s)


def _art_transformer(ox: float, p: dict[str, str], d: dict[str, Any]) -> str:
    s: list[str] = []
    # Example tokens: the landmark genes CellGemma most often emits in the biopsy's true direction.
    cands = sorted((r for rows in d["recurrence"].values() for r in rows if r["concordant"] > 0),
                   key=lambda r: (-r["concordant"], r["gene"]))
    pills: list[tuple[str, str]] = []
    used = 0.0
    for r in cands:
        label = ("+" if r["true"] > 0 else "-") + r["gene"]
        w = len(label) * 6.4 + 22
        if used + w <= 186 and len(pills) < 3:
            pills.append((label, "accent2" if r["true"] > 0 else "danger"))
            used += w
    x = ox + 22
    for label, col in pills:
        w = len(label) * 6.4 + 14
        s.append(f'<rect x="{x:.1f}" y="62" width="{w:.1f}" height="19" rx="9.5" fill="{p[col]}" fill-opacity="0.16" stroke="{p[col]}"/>')
        s.append(_t(x + w / 2, 75.5, label, p, size=10.5, weight=600, fill=col, mono=True, anchor="middle"))
        x += w + 8
    for j, y in enumerate((92, 114, 136)):
        s.append(f'<rect x="{ox + 22 + j * 4}" y="{y}" width="{172 - j * 8}" height="17" rx="5" fill="{p["panel"]}" stroke="{p["accent"]}" stroke-opacity="{0.9 - j * 0.2:.2f}"/>')
        for k in range(10):
            s.append(f'<rect x="{ox + 32 + j * 4 + k * 15.5:.1f}" y="{y + 6}" width="9" height="5" rx="1.5" fill="{p["accent"]}" fill-opacity="{0.25 + ((k + j) % 4) * 0.15:.2f}"/>')
    toks = [ox + 30 + k * 22 for k in range(8)]
    for a, b in [(0, 3), (1, 5), (2, 7), (4, 6), (0, 6)]:
        mx = (toks[a] + toks[b]) / 2 + 5
        h = 160 + (toks[b] - toks[a]) / 9
        s.append(f'<path d="M{toks[a] + 5} 190 Q{mx} {h:.1f} {toks[b] + 5} 190" fill="none" stroke="{p["muted"]}" stroke-width="1"/>')
    for k, tx in enumerate(toks):
        s.append(f'<rect x="{tx}" y="192" width="11" height="11" rx="2.5" fill="{p["accent"] if k % 3 == 0 else p["slate"]}"/>')
    return "\n".join(s)


def _art_decoder(ox: float, p: dict[str, str], d: dict[str, Any]) -> str:
    s: list[str] = []
    for r in range(8):
        for c in range(8):
            v = ((r * 5 + c * 3) % 9) / 8.0
            col = p["accent"] if (r + c) % 3 else p["danger"]
            s.append(f'<rect x="{ox + 14 + c * 11}" y="{64 + r * 11}" width="9" height="9" rx="1.5" fill="{col}" fill-opacity="{0.15 + 0.7 * v:.2f}"/>')
    s.append(f'<path d="M{ox + 108} 108 L{ox + 124} 108 M{ox + 119} 103 L{ox + 125} 108 L{ox + 119} 113" stroke="{p["muted"]}" stroke-width="1.4" fill="none"/>')
    cx = ox + 168
    s.append(f'<line x1="{cx}" y1="62" x2="{cx}" y2="154" stroke="{p["muted"]}" stroke-width="1"/>')
    widths = [14, -9, 22, -5, 8, -18, 4, 12, -11, 6, -3, 16]
    for k, w in enumerate(widths):
        x = cx if w > 0 else cx + w
        s.append(f'<rect x="{x}" y="{64 + k * 7.5:.1f}" width="{abs(w)}" height="5" rx="1" fill="{p["accent2"] if w > 0 else p["danger"]}"/>')
    # True amplitude contrast: decoded vs biopsy peak |log-delta| (OSCC, tahoe), same scale
    bw = 96.0
    dec_w = max(2.0, bw * float(d["amp_cg"]) / float(d["amp_true"]))
    s.append(_t(ox + 14, 167, "largest gene change (log units)", p, size=10, fill="muted", mono=True))
    s.append(_t(ox + 14, 184, f"predicted {float(d['amp_cg']):.2f}", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 106}" y="176" width="{dec_w:.1f}" height="9" rx="2" fill="{p["accent"]}"/>')
    s.append(_t(ox + 14, 204, f"biopsy {float(d['amp_true']):.2f}", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 106}" y="196" width="{bw:.0f}" height="9" rx="2" fill="{p["warn"]}"/>')
    return "\n".join(s)


def _art_gate(ox: float, p: dict[str, str], d: dict[str, Any]) -> str:
    s: list[str] = []
    n = d["n_perm"]
    cols = 10
    for k in range(n):
        r, c = divmod(k, cols)
        s.append(f'<circle cx="{ox + 18 + c * 7}" cy="{66 + r * 6.6:.1f}" r="2.2" fill="{p["slate"]}"/>')
    s.append(f'<path d="M{ox + 96} 96 l6 -6 l6 6 l-6 6 Z" fill="{p["accent2"]}"/>')
    s.append(_t(ox + 112, 92, f"p = {d['perm_p']}", p, size=11, weight=600, fill="accent", mono=True))
    s.append(_t(ox + 112, 108, f"{d['perm_beaten']}/{n} beaten", p, size=10.5, fill="muted", mono=True))
    scale = 480.0
    cg = float(d["parse_cg"])
    d0 = float(d["parse_d0"])
    s.append(_t(ox + 14, 154, "CellGemma", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 86}" y="146" width="{cg * scale:.1f}" height="9" rx="2" fill="{p["ink"]}"/>')
    s.append(_t(ox + 92 + cg * scale, 154, f"{cg:.3f}", p, size=10.5, fill="ink2", mono=True))
    s.append(_t(ox + 14, 174, "Baseline", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 86}" y="166" width="{d0 * scale:.1f}" height="9" rx="2" fill="{p["slate"]}"/>')
    s.append(_t(ox + 92 + d0 * scale, 174, f"{d0:.3f}", p, size=10.5, fill="ink2", mono=True))
    s.append(_t(ox + 14, 202, "parse: baseline wins", p, size=10.5, weight=600, fill="danger", mono=True))
    return "\n".join(s)


_STAGE_ART = [_art_tissue, _art_droplet, _art_transformer, _art_decoder, _art_gate]


# --------------------------------------------------------------------------------------
# README figures
# --------------------------------------------------------------------------------------

def _svg_open(w: int, h: int, sha: str, title: str, p: dict[str, str]) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">',
        f"<title>{title}</title>",
        f"<!-- Provenance: dataset_sha256={sha}; generated by scripts/build_docs_and_site.py -->",
        f'<rect width="{w}" height="{h}" rx="16" fill="{p["bg"]}"/>',
    ]


def build_hero_svg(data: dict[str, Any], d: dict[str, Any], theme: str) -> str:
    p = PALETTES[theme]
    w, h = 1248, 560
    out = _svg_open(w, h, data["dataset_sha256"], "OralCell-Perturb-Bench hero banner", p)
    out.append(f'<rect x="12" y="12" width="{w - 24}" height="{h - 24}" rx="14" fill="{p["panel"]}" stroke="{p["line"]}"/>')
    out.append(_t(48, 62, "ZERO-SHOT CLINICAL FALSIFICATION BENCHMARK", p, size=12, weight=600, fill="accent", mono=True))
    out.append(_t(48, 98, "OralCell-Perturb-Bench", p, size=32, weight=700))
    out.append(_t(48, 126, "Can a single-cell AI model predict how oral cancer and gum-disease cells change? "
                  "Research use only, not a diagnostic.", p, size=14.5, fill="ink2"))
    out.append(_t(w - 48, 62, "Dr. Roi Castrellon, DDS", p, size=12.5, weight=600, fill="ink2", anchor="end"))
    out.append(f'<line x1="48" y1="148" x2="{w - 48}" y2="148" stroke="{p["line"]}"/>')
    out.append(schematic_svg(p, d, x0=24, y0=156))
    kpis = [
        ("Gene placement vs random", f"p = {d['perm_p']}", f"beat {d['perm_beaten']}/{d['n_perm']} shuffles in 4/4 setups", "ink"),
        ("CellGemma vs baseline (parse)", f"{d['parse_cg']} vs {d['parse_d0']}", f"baseline wins; model ahead on {d['parse_wins']}/{d['n_perio']} cells", "ink"),
        ("Effect size shrinkage", f"{d['amp_peak_min']} to {d['amp_peak_max']}", f"OSCC tahoe: {d['amp_true']} biopsy vs {d['amp_cg']}", "warn"),
        ("Token direction vs biopsy", f"{d['conc_oscc']} | {d['conc_perio']}", "OSCC | perio; 50% is a coin flip", "ink"),
    ]
    for i, (lab, val, sub, col) in enumerate(kpis):
        x = 48 + i * 292
        out.append(f'<rect x="{x}" y="446" width="276" height="88" rx="10" fill="{p["surface"]}" stroke="{p["line"]}"/>')
        out.append(f'<rect x="{x}" y="446" width="4" height="88" rx="2" fill="{p[col]}"/>')
        out.append(_t(x + 18, 470, lab, p, size=11.5, weight=600, fill="muted"))
        out.append(_t(x + 18, 500, val, p, size=21, weight=700, fill=col, mono=True))
        out.append(_t(x + 18, 521, sub, p, size=10.5, fill="muted", mono=True))
    out.append("</svg>\n")
    return "\n".join(out)


def build_fig1_svg(data: dict[str, Any], d: dict[str, Any], theme: str) -> str:
    p = PALETTES[theme]
    res = data["results"]
    w, h = 1080, 430
    out = _svg_open(w, h, data["dataset_sha256"], "Figure 1. CellGemma E4B versus Delta_0 mean Pearson r", p)
    out.append(_t(40, 44, "Figure 1. CellGemma E4B versus Delta_0, mean per-cell Pearson r", p, size=18, weight=700))
    out.append(_t(40, 68, f"0 = no match, 1 = perfect, over all {d['n_genes']} genes. Whiskers: cell-level 95% bootstrap CI "
                  f"(cells are not independent donors). The model leads by at most {d['win_margin_max']}.", p, size=12.5, fill="muted"))
    # legend
    out.append(f'<circle cx="46" cy="92" r="6" fill="{p["accent"]}"/>')
    out.append(_t(58, 96, "CellGemma E4B (mean, cell-level 95% CI)", p, size=12, fill="ink2"))
    out.append(f'<rect x="330" y="86" width="12" height="12" rx="2" fill="none" stroke="{p["muted"]}" stroke-width="2"/>')
    out.append(_t(350, 96, "Baseline Delta_0: the decoder's average training shift, no model input", p, size=12, fill="ink2"))
    pl, pr = 250, 740
    zero = (pl + pr) / 2
    dom = 0.30
    sx = (pr - pl) / (2 * dom)
    top, step = 128, 64
    bottom = top + step * 4 - 10
    for tick in (-0.30, -0.20, -0.10, 0.0, 0.10, 0.20, 0.30):
        tx = zero + tick * sx
        out.append(f'<line x1="{tx:.1f}" y1="{top - 14}" x2="{tx:.1f}" y2="{bottom}" stroke="{p["line"]}" '
                   f'stroke-width="{1.4 if tick == 0 else 1}"{"" if tick == 0 else " stroke-dasharray=\"2 4\""}/>')
        out.append(_t(tx, bottom + 20, f"{tick:+.2f}" if tick else "0.00", p, size=11, fill="muted", mono=True, anchor="middle"))
    out.append(_t(zero, bottom + 42, "Pearson r between predicted and true biopsy log-expression delta", p, size=12, fill="muted", anchor="middle"))
    out.append(_t(pr + 30, top - 20, "CellGemma", p, size=11, weight=600, fill="accent", mono=True))
    out.append(_t(pr + 126, top - 20, "Baseline", p, size=11, weight=600, fill="muted", mono=True))
    out.append(_t(pr + 214, top - 20, "Cells won", p, size=11, weight=600, fill="muted", mono=True))
    for i, (key, cohort, short, dec) in enumerate(SETUPS):
        r = res[key]
        y = top + i * step + 14
        cg, d0 = r["cellgemma_pearson_mean"], r["delta_0_pearson_mean"]
        lo, hi = r["cellgemma_pearson_ci95"]
        out.append(_t(40, y - 2, f"{short} / {dec}", p, size=13.5, weight=600))
        out.append(_t(40, y + 15, f"n = {r['n_cells']} cells", p, size=11, fill="muted", mono=True))
        out.append(f'<line x1="{zero + d0 * sx:.1f}" y1="{y + 4}" x2="{zero + cg * sx:.1f}" y2="{y + 4}" stroke="{p["slate"]}" stroke-width="1.5"/>')
        out.append(f'<rect x="{zero + d0 * sx - 6:.1f}" y="{y - 2}" width="12" height="12" rx="2" fill="{p["panel"]}" stroke="{p["muted"]}" stroke-width="2"/>')
        out.append(f'<line x1="{zero + lo * sx:.1f}" y1="{y + 4}" x2="{zero + hi * sx:.1f}" y2="{y + 4}" stroke="{p["accent"]}" stroke-width="2.4"/>')
        for v in (lo, hi):
            out.append(f'<line x1="{zero + v * sx:.1f}" y1="{y - 2}" x2="{zero + v * sx:.1f}" y2="{y + 10}" stroke="{p["accent"]}" stroke-width="2"/>')
        out.append(f'<circle cx="{zero + cg * sx:.1f}" cy="{y + 4}" r="6.5" fill="{p["accent"]}"/>')
        out.append(_t(pr + 30, y + 8, f"{cg:.4f}", p, size=12.5, weight=600, fill="accent", mono=True))
        win = r["beats_delta_0_pearson"]
        out.append(_t(pr + 126, y + 8, f"{d0:.4f}", p, size=12.5, weight=600 if win else 700, fill="muted" if win else "ink", mono=True))
        out.append(_t(pr + 214, y + 8, f"{d['cell_wins'][key]} / {r['n_cells']}", p, size=12.5, weight=600,
                      fill="ink2" if win else "danger", mono=True))
    out.append("</svg>\n")
    return "\n".join(out)


def build_fig2_svg(data: dict[str, Any], d: dict[str, Any], theme: str) -> str:
    p = PALETTES[theme]
    w, h = 1248, 380
    out = _svg_open(w, h, data["dataset_sha256"], "Figure 2. Biopsy to falsification pipeline", p)
    out.append(_t(40, 44, "Figure 2. From oral biopsy to a falsification check", p, size=18, weight=700))
    out.append(_t(40, 68, "Stage 1: CellGemma E4B lists genes it expects to rise or fall. Stage 2: a decoder trained on lab-grown cells turns "
                  f"the list into a {d['n_genes']}-gene change. Two controls try to refute it.", p, size=12.5, fill="muted"))
    out.append(schematic_svg(p, d, x0=24, y0=84))
    out.append("</svg>\n")
    return "\n".join(out)


# --------------------------------------------------------------------------------------
# README
# --------------------------------------------------------------------------------------

def _picture(name: str, alt: str) -> list[str]:
    return [
        '<p align="center">',
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="assets/{name}_dark.svg">',
        f'    <img src="assets/{name}_light.svg" alt="{alt}" width="100%">',
        "  </picture>",
        "</p>",
    ]


def build_readme(data: dict[str, Any], payload: dict[str, Any], d: dict[str, Any]) -> str:
    res = data["results"]
    lines = ["# OralCell-Perturb-Bench", ""]
    lines += _picture("hero_banner", "OralCell-Perturb-Bench: five-stage workflow and headline metrics")
    lines += [
        "",
        '<p align="center">',
        f'  <a href="{PAGES_URL}"><img src="https://img.shields.io/badge/Interactive%20Studio-GitHub%20Pages-0F766E?style=for-the-badge" alt="Interactive Studio"></a>',
        f'  <a href="{REPO_URL}/actions/workflows/ci.yml"><img src="{REPO_URL}/actions/workflows/ci.yml/badge.svg" alt="CI"></a>',
        "</p>",
        "",
        "> **What this is.** `OralCell-Perturb-Bench` is an automated validation gate for biotech and dental research teams. "
        f"It scores a single-cell AI model against real oral biopsies, and here it caught a {d['amp_ratio']} petri-dish-to-biopsy gap "
        "before any wet-lab money was spent.",
        ">",
        "> **Benchmark harness: working** (cached, reproducible, tested, no GPU or model call at build time). "
        f"**Model under test (`{data['exact_model_id']}`, zero-shot): falsified on effect size.** "
        "A negative model result is the gate doing its job.",
        "",
        "## The 15-second answer",
        "",
        f"I tested whether `{data['exact_model_id']}`, with no fine-tuning, can predict how real human oral cells change in two diseases:",
        "",
        "- **Oral squamous cell carcinoma (OSCC, `GSE103322`).** The input is cancer cells in partial epithelial-to-mesenchymal transition "
        "(p-EMT): the invasive-front cells linked to deeper invasion and lymph node spread.",
        f"- **Severe periodontitis (`GSE164241`).** The input is {d['n_perio']} immune cells (`PTPRC+` leukocytes) from healthy gingiva of "
        f"{len(d['perio_donors'])} donors, compared against periodontitis gingiva (alveolar bone loss) from {len(d['perio_target_donors'])} other donors.",
        "",
        "The answer splits in two:",
        "",
        f"1. **Better than random, but weak.** Placing the predicted change on the genes CellGemma chose beat {d['perm_beaten']} of {d['n_perm']} "
        f"placements on random expressed genes (`p = {d['perm_p']}`) in {d['n_setups_pass_perm']} of 4 setups (on `parse` the model's own change still lowers r, only less than random placements do). "
        "Each setup contributes one test on its cohort-centroid prediction, not one per donor or per cell. This shows that gene placement matters, "
        f"not that the biology is right: CellGemma's UP and DOWN calls agree with the biopsy direction for only {d['conc_oscc']} (OSCC) and "
        f"{d['conc_perio']} (periodontitis) of emitted genes, close to a coin flip.",
        f"2. **Effect sizes fail.** Mean per-cell Pearson r stays between `{d['r_min']}` and `{d['r_max']}` across setups (single cells span `{d['cell_r_min']}` to `{d['cell_r_max']}`). On `parse` the baseline "
        f"(`{d['parse_d0']}`) beats CellGemma (`{d['parse_cg']}`), which wins on only {d['parse_wins']} of {d['n_perio']} cells; on the other three setups "
        f"CellGemma leads by only `{d['win_margin_min']}` to `{d['win_margin_max']}`. Predicted changes are {d['amp_peak_min']} to {d['amp_peak_max']} "
        f"smaller than the biopsy at their peak ({d['amp_ratio']} on OSCC `tahoe`: `{d['amp_true']}` versus `{d['amp_cg']}`).",
        "",
        "Three separate questions, scored separately so one failure cannot hide behind another:",
        "",
        "| Question | Stage | Answer | Evidence |",
        "| :--- | :--- | :--- | :--- |",
        f"| Did it pick genes that really change? | Stage 1 gene selection | Partly: enriched but sparse | Recall@100 `{d['s1_oscc_recall']}` vs `{d['s1_oscc_recall_null']}` "
        f"for expression-matched random picks on OSCC ({d['s1_oscc_enrich']}), `{d['s1_perio_recall']}` vs `{d['s1_perio_recall_null']}` on periodontitis "
        f"({d['s1_perio_enrich']}); perm `p = {d['s1_oscc_p']}` and `{d['s1_perio_p']}` |",
        f"| Did it call the direction? | Stage 1 sign | No: close to a coin flip | {d['conc_oscc']} (OSCC) and {d['conc_perio']} (periodontitis) of emitted UP / DOWN calls match the biopsy |",
        f"| Did it size the change? | Stage 2 amplitude | No | Predicted peaks {d['amp_peak_min']} to {d['amp_peak_max']} smaller than the biopsy ({d['amp_ratio']} on OSCC `tahoe`) |",
        "",
        "**Required input.** Single-cell RNA sequencing of a tissue biopsy "
        f"({d['n_genes']} genes per cell). Not a photo, saliva test, or radiograph. Research use only; not a diagnostic.",
        "",
        "**Who uses this, and what next.** Translational labs deciding whether single-cell AI models are ready to guide oral experiments. "
        "Today, treat CellGemma's gene list as an unvalidated hypothesis list (its direction is often wrong) and do not use its predicted effect sizes.",
        "",
        "## Does CellGemma's gene list point the right way?",
        "",
        "The landmark oral genes CellGemma emits most often, scored against the true biopsy change. "
        "OSCC truth is non-p-EMT minus p-EMT cancer cells (the prompt asked the model to reverse p-EMT); periodontitis truth is "
        "periodontitis minus healthy leukocytes. A cell counts as right when its token sign matches the sign of the true change.",
        "",
        "| Cohort | Gene | True change | Cells UP | Cells DOWN | Cells in the right direction |",
        "| :--- | :--- | ---: | ---: | ---: | ---: |",
    ]
    names = {"oscc": "OSCC", "perio": "Periodontitis"}
    for cohort, rows in d["recurrence"].items():
        for row in rows:
            lines.append(f"| {names[cohort]} | `{row['gene']}` | `{row['true']:+.3f}` | {row['up']} | {row['down']} | "
                         f"{row['concordant']} / {row['emitted']} |")
    lines += [
        "",
        f"Across every emitted token (genes with zero true change excluded): OSCC {d['conc_oscc_n']} agree ({d['conc_oscc']}); "
        f"periodontitis {d['conc_perio_n']} ({d['conc_perio']}).",
        "",
    ]
    lines += [
        "## Stage 1 gene selection: did CellGemma pick genes that really change?",
        "",
        "This ignores sign and amplitude and asks only whether the genes CellGemma names are the genes the biopsy moves. "
        f"Each cell's prompt lists its top 1,000 expressed genes; CellGemma names about {d['s1_oscc_per_cell']} (OSCC) and {d['s1_perio_per_cell']} "
        f"(periodontitis) distinct genes per cell, and only {d['s1_oscc_in_prompt']} and {d['s1_perio_in_prompt']} of them come from that list. "
        f"The null redraws, {d['s1_n_perm']:,} times, the same number of genes per cell at the same expression level: picks from the prompt come from "
        "the same 100-rank bin of that cell's list, and picks outside it come from the same cohort-wide expression bin. "
        "Computed from the cached responses alone (`scripts/compute_stage1_enrichment.py`, zero API calls).",
        "",
        f"| Cohort | Recall@{d['s1_top_k']} (CellGemma) | Recall@{d['s1_top_k']} (matched random) | Enrichment | Mean abs true change (CellGemma / random) | Top-{d['s1_top_k']} genes ever named | Perm p |",
        "| :--- | ---: | ---: | ---: | :---: | ---: | ---: |",
        f"| OSCC | `{d['s1_oscc_recall']}` | `{d['s1_oscc_recall_null']}` | {d['s1_oscc_enrich']} | `{d['s1_oscc_abs']}` / `{d['s1_oscc_abs_null']}` | {d['s1_oscc_ever']} | `{d['s1_oscc_p']}` |",
        f"| Periodontitis | `{d['s1_perio_recall']}` | `{d['s1_perio_recall_null']}` | {d['s1_perio_enrich']} | `{d['s1_perio_abs']}` / `{d['s1_perio_abs_null']}` | {d['s1_perio_ever']} | `{d['s1_perio_p']}` |",
        "",
        f"Reading it: gene discovery is real but thin. On Recall@{d['s1_top_k']} CellGemma beats {d['s1_oscc_beaten']:,} (OSCC) and {d['s1_perio_beaten']:,} (periodontitis) "
        f"of {d['s1_n_perm']:,} expression-matched random draws, yet the average cell still names only {d['s1_oscc_recall']} and {d['s1_perio_recall']} of the {d['s1_top_k']} most-changed genes. "
        "Without expression matching the picture differs by cohort: counting each gene once, genes CellGemma ever named have a lower median absolute change "
        f"than prompt genes it never named on OSCC (`{d['s1_oscc_mw_sel']}` vs `{d['s1_oscc_mw_unsel']}`, Mann-Whitney AUC {d['s1_oscc_mw_auc']}) and a higher one "
        f"on periodontitis (`{d['s1_perio_mw_sel']}` vs `{d['s1_perio_mw_unsel']}`, AUC {d['s1_perio_mw_auc']}), because the most expressed OSCC genes carry the largest shifts "
        "and CellGemma mostly names genes outside its prompt. This unmatched contrast is descriptive only (genes are co-regulated, not independent, so it carries no p-value). Cells from one donor or tumour share picks, so the permutation p is conditional on these cells, not on new patients.",
        "",
    ]
    lines += ["## Pipeline", ""]
    lines += _picture("fig2_stage1_stage2_architecture", "Five-stage pipeline from oral biopsy to falsification gate")
    lines += [
        "",
        "## Live benchmark results",
        "",
        "Confidence intervals are cell-level bootstraps; cells from one donor are not independent, so they are narrower than donor-level intervals would be.",
        "",
        "| Cohort | Decoder | Cells | CellGemma r (cell-level 95% CI) | Baseline r (cell-level 95% CI) | Cells won | Top-100 DEG r (CG / baseline) | Donor-level r (mean, range) | Perm p |",
        "| :--- | :--- | ---: | :---: | :---: | ---: | :---: | :---: | ---: |",
    ]
    for key, cohort, _short, dec in SETUPS:
        r = res[key]
        dl = r.get("donor_level")
        donor = (f"`{dl['donor_pearson_mean']:.4f}` (`{dl['donor_pearson_min']:.4f}` to `{dl['donor_pearson_max']:.4f}`, N = {dl['n_donors']})"
                 if dl else "not tracked")
        lo, hi = r["cellgemma_pearson_ci95"]
        dlo, dhi = d["d0_ci"][key]
        lines.append(
            f"| {cohort} | `{dec}` | {r['n_cells']} | `{r['cellgemma_pearson_mean']:.4f}` (`{lo:.4f}` to `{hi:.4f}`) | "
            f"`{r['delta_0_pearson_mean']:.4f}` (`{dlo:.4f}` to `{dhi:.4f}`) | {d['cell_wins'][key]} / {r['n_cells']} | "
            f"`{r['cellgemma_top100_deg_pearson']:.4f}` / `{r['delta_0_top100_deg_pearson']:.4f}` | "
            f"{donor} | `{r['residual_perm_p_value']:.4f}` |"
        )
    lines += ["", f"On `dong`, CellGemma is ahead in {d['dong_donor_wins']} of 3 donors; cells from one donor are not independent.", ""]
    lines += _picture("fig1_cohort_vs_null", "CellGemma E4B versus Delta_0 with 95% confidence intervals")
    lines += [
        "",
        "## Glossary",
        "",
        f"- **Pearson r:** agreement between the predicted and the true {d['n_genes']}-gene log-expression change (1 is perfect, 0 is no linear agreement).",
        "- **Baseline (Delta_0):** emits zero gene tokens, so the decoder returns only its average training shift. It is not zero change. A model must beat it to justify its compute.",
        f"- **Perm p:** one test per setup on one cohort-centroid prediction (the mean predicted change over all of that setup's cells), not a donor-level test. The statistic is the gain in Pearson r that CellGemma's own change adds on top of the baseline; "
        f"the same values are shuffled onto random expressed genes {d['n_perm']} times, and `p = (k + 1) / (n + 1)` where `k` counts shuffles that gain at least as much. "
        f"`p = {d['perm_p']}` means none did. On `parse` the observed gain is negative, so there it only shows the model's change hurts r less than shuffled values. "
        "The shuffled values are Stage 2 decoder output (they are not re-decoded per shuffle), so it tests Stage 1 and Stage 2 together; it is not a decoder-free test of gene choice (the Stage 1 enrichment section is that test).",
        f"- **Dir. conc.:** share of all genes with a non-zero true change whose full predicted change (baseline plus tokens) has the matching sign; every setup is at or below {d['dir_conc_max']}. "
        "A prediction of exactly zero counts as a miss, so 0.5 is not its chance level. It differs from the token-level direction figure above, which counts only emitted genes.",
        "- **sciplex, tahoe:** decoders that learned from cancer cell lines treated with drugs in a dish (paired with OSCC).",
        "- **dong, parse:** decoders that learned from blood immune cells stimulated with cytokines in a dish (paired with periodontitis).",
        "",
        "## Red-team audit and limitations",
        "",
        f"1. **Donor and tumour pseudoreplication.** The {d['n_perio']} periodontitis input cells come from {len(d['perio_donors'])} healthy donors "
        f"({', '.join(d['perio_donors'])}), 20 cells each, and the target from {len(d['perio_target_donors'])} different periodontitis donors "
        f"({', '.join(d['perio_target_donors'])}): N = {len(d['perio_donors']) + len(d['perio_target_donors'])} people. The {d['n_oscc']} OSCC input cells carry "
        f"{d['oscc_n_units']} sample-name prefixes as labelled in GSE103322 (formats are mixed, such as HN25 and HNSCC25, so the true tumour count may be lower), "
        f"and {d['oscc_top_unit']} alone supplies {d['oscc_top_n']}. On the target side {d['oscc_tg_top_unit']} supplies {d['oscc_tg_top_n']} of {d['n_oscc_target']} cells "
        f"while {d['oscc_top_unit']} supplies only {d['oscc_top_unit_tg_n']}, so the OSCC truth also carries tumour-to-tumour differences. Cell-level intervals understate this variance; "
        "the studio plots every periodontitis donor separately.",
        f"2. **Wrong-direction tokens.** Only {d['conc_oscc']} (OSCC) and {d['conc_perio']} (periodontitis) of emitted UP / DOWN calls match the biopsy sign. "
        f"On the 100 most-changed genes the split is {d['conc_oscc_top']} (OSCC) and {d['conc_perio_top']} (periodontitis), the second below 50% (a token count; the same gene repeats across cells, so this is not an independent N). "
        "The permutation test is sign-aware, but it only asks whether the model beats shuffled copies of its own values, so it can pass while about half of all calls point the wrong way.",
        "3. **Out-of-distribution domain shift.** All four decoders learned short in vitro perturbations, not chronic in vivo disease states. "
        f"Peak amplitude compression spans {d['amp_peak_min']} to {d['amp_peak_max']} across setups ({d['amp_p99_min']} to {d['amp_p99_max']} at the 99th percentile).",
        "4. **Compositional confounding.** The periodontitis target compares unpaired healthy and diseased leukocyte pools. T cells make up "
        f"{d['perio_in_t']} of {d['n_perio']} input cells but {d['perio_tg_t']} of {d['n_perio']} target cells, so the target mixes cell-type proportion shifts with cell-intrinsic change.",
        f"5. **Correlation dilution and token horizon.** Correlations run over all {d['n_genes']} genes, and `max_completion_tokens = {data['max_completion_tokens']}` caps Stage 1 at roughly 128 signed tokens per cell.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "pip install -e \".[dev]\"",
        "pytest -v",
        "python scripts/build_docs_and_site.py",
        "```",
        "",
        "The build reads only cached results; it makes no model, GPU, or network call.",
        "",
        f"**Provenance:** `run_id = {data['run_id']}`, `dataset_sha256 = {data['dataset_sha256']}`, "
        f"`total_tokens = {d['tokens']}`, `cache_hits = {d['cache_hits']}`, `live_http_calls = {d['live_calls']}`, `laptop_gpu_watts = {d['gpu_watts']}`.",
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------------------
# Studio HTML
# --------------------------------------------------------------------------------------

def _stats_rows(data: dict[str, Any], d: dict[str, Any]) -> str:
    res = data["results"]
    rows = []
    for key, cohort, short, dec in SETUPS:
        r = res[key]
        lo, hi = r["cellgemma_pearson_ci95"]
        margin = r["cellgemma_pearson_mean"] - r["delta_0_pearson_mean"]
        dl = r.get("donor_level")
        donor = f"{dl['donor_pearson_min']:.4f}<span class=\"ci\">to {dl['donor_pearson_max']:.4f}</span>" if dl else "not tracked"
        win = r["beats_delta_0_pearson"]
        dlo, dhi = d["d0_ci"][key]
        rows.append(
            "<tr>"
            f'<th scope="row"><span class="cell-cohort">{short}</span><span class="cell-dec">{dec}</span></th>'
            f'<td class="num strong">{r["cellgemma_pearson_mean"]:.4f}<span class="ci">{lo:.4f} to {hi:.4f}</span></td>'
            f'<td class="num">{r["delta_0_pearson_mean"]:.4f}<span class="ci">{dlo:.4f} to {dhi:.4f}</span></td>'
            f'<td class="num {"" if win else "neg"}">{margin:+.4f}</td>'
            f'<td class="num {"" if win else "neg"}">{d["cell_wins"][key]} / {r["n_cells"]}</td>'
            f'<td class="num">{r["cellgemma_spearman_mean"]:.4f}<span class="ci">{r["delta_0_spearman_mean"]:.4f}</span></td>'
            f'<td class="num">{r["cellgemma_top100_deg_pearson"]:.4f}<span class="ci">{r["delta_0_top100_deg_pearson"]:.4f}</span></td>'
            f'<td class="num">{r["directional_concordance"]:.3f}</td>'
            f'<td class="num">{r["mae"]:.4f}</td>'
            f'<td class="num">{donor}</td>'
            f'<td class="num">{r["residual_perm_p_value"]:.4f}</td>'
            f'<td><span class="verdict {"pass" if win else "fail"}">{"CellGemma ahead" if win else "Baseline ahead"}</span></td>'
            "</tr>"
        )
    return "\n".join(rows)


def _marker_rows_html(d: dict[str, Any]) -> str:
    names = {"oscc": "OSCC", "perio": "Perio"}
    out = []
    for cohort, rows in d["recurrence"].items():
        for row in rows:
            share = row["concordant"] / row["emitted"]
            out.append(
                "<tr>"
                f'<th scope="row"><span class="cell-cohort">{names[cohort]}</span></th>'
                f'<td><button class="gene-link" data-gene="{row["gene"]}" data-cohort="{cohort}">{row["gene"]}</button></td>'
                f'<td class="num">{row["true"]:+.3f}</td>'
                f'<td class="num">{row["up"]}</td><td class="num">{row["down"]}</td>'
                f'<td class="num {"" if share >= 0.5 else "neg"}">{row["concordant"]} / {row["emitted"]}</td>'
                f'<td><span class="bar-track"><span class="bar-fill" style="width:{share * 100:.0f}%"></span></span></td>'
                "</tr>"
            )
    return "\n".join(out)


def _ot_rows(payload: dict[str, Any]) -> str:
    return "\n".join(
        f'<tr><th scope="row"><button class="gene-link" data-gene="{o["gene"]}">{o["gene"]}</button></th>'
        f'<td>{o["disease"]}</td><td>{o["role"]}</td><td>{o["tractability"]}</td></tr>'
        for o in payload["opentargets"]
    )


def _json_for_script(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def build_html(data: dict[str, Any], payload: dict[str, Any], d: dict[str, Any]) -> str:
    tpl = TEMPLATE_PATH.read_text(encoding="utf-8")
    res = data["results"]
    ot_source = payload["opentargets"][0].get("source", "curated")
    repl = {
        "SCHEMATIC_SVG": schematic_svg(CSS_PALETTE, d, interactive=True),
        "STATS_ROWS": _stats_rows(data, d),
        "OT_ROWS": _ot_rows(payload),
        "OT_SOURCE": ot_source,
        "RESULTS_JSON": _json_for_script(res),
        "PAYLOAD_JSON": _json_for_script(payload),
        "DERIVED_JSON": _json_for_script(d),
        "META_JSON": _json_for_script({k: data[k] for k in ("run_id", "dataset_sha256", "exact_model_id", "precision", "max_completion_tokens", "timestamp_utc")}),
        "REPO_URL": REPO_URL,
        "MODEL_ID": data["exact_model_id"],
        "PRECISION": data["precision"],
        "RUN_ID": data["run_id"],
        "SHA": data["dataset_sha256"],
        "MAX_TOK": str(data["max_completion_tokens"]),
        "PROMPT_TOK": f"{data['api_stats']['prompt_tokens']:,}",
        "COMPLETION_TOK": f"{data['api_stats']['completion_tokens']:,}",
        "PARSE_CG_CI_LO": f"{res['periodontitis_immune/parse']['cellgemma_pearson_ci95'][0]:.4f}",
        "PARSE_CG_CI_HI": f"{res['periodontitis_immune/parse']['cellgemma_pearson_ci95'][1]:.4f}",
    }
    for k, v in d.items():
        if isinstance(v, (str, int, float)):
            repl.setdefault(f"D_{k.upper()}", str(v))
    repl["D_PERIO_DONORS"] = ", ".join(d["perio_donors"])
    repl["D_N_PERIO_DONORS"] = str(len(d["perio_donors"]))
    repl["D_PERIO_TARGET_DONORS"] = ", ".join(d["perio_target_donors"])
    repl["D_N_PERIO_TARGET_DONORS"] = str(len(d["perio_target_donors"]))
    repl["D_N_PEOPLE"] = str(len(d["perio_donors"]) + len(d["perio_target_donors"]))
    repl["MARKER_ROWS"] = _marker_rows_html(d)

    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in repl:
            raise KeyError(f"Unknown template placeholder: {key}")
        return repl[key]

    html = re.sub(r"\{\{([A-Z0-9_]+)\}\}", sub, tpl)
    assert "{{" not in html, "Unresolved template placeholder"
    return html


def main() -> int:
    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    payload = json.loads(PAYLOAD_PATH.read_text(encoding="utf-8"))
    d = compute_derived(data, payload)
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    for theme in ("light", "dark"):
        (assets / f"hero_banner_{theme}.svg").write_text(build_hero_svg(data, d, theme), encoding="utf-8")
        (assets / f"fig1_cohort_vs_null_{theme}.svg").write_text(build_fig1_svg(data, d, theme), encoding="utf-8")
        (assets / f"fig2_stage1_stage2_architecture_{theme}.svg").write_text(build_fig2_svg(data, d, theme), encoding="utf-8")
    (ROOT / "README.md").write_text(build_readme(data, payload, d), encoding="utf-8")
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / ".nojekyll").write_text("", encoding="utf-8")
    (docs / "index.html").write_text(build_html(data, payload, d), encoding="utf-8")
    print("Built README.md, docs/index.html, and 6 SVG figures from cached JSON.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
