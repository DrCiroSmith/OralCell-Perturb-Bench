"""Single-source-of-truth generator for OralCell-Perturb-Bench SVG figures, README.md, and docs/index.html.

Every number rendered here is read from data/results/live_cellgemma_benchmark.json and
data/results/workbench_payload.json. No model, GPU, or network call is made at build time.
The interactive studio markup lives in scripts/studio_template.html; this script only
computes derived values and injects them.
"""

from __future__ import annotations

import json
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

LANDMARK_MARKERS = {
    "oscc": [("MMP1", "up"), ("SERPINE2", "up"), ("CDH1", "down"), ("EPCAM", "down"),
             ("DSP", "down"), ("KRT17", "down"), ("KRT19", "down")],
    "perio": [("CXCL13", "up"), ("MZB1", "up"), ("HLA-A", "up"), ("HLA-B", "up"),
              ("HLA-C", "up"), ("S100A8", "up"), ("S100A9", "up"), ("NFKBIA", "up")],
}


def _fmt_ratio(x: float) -> str:
    return f"{x:.1f}x" if x < 100 else f"{x:.0f}x"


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
    recurrence: dict[str, list[dict[str, Any]]] = {}
    for cohort, markers in LANDMARK_MARKERS.items():
        rows = []
        for gene, direction in markers:
            n = sum(1 for c in cells[cohort] if gene in c[direction])
            rows.append({"gene": gene, "dir": direction, "n": n, "of": len(cells[cohort])})
        recurrence[cohort] = rows

    cg_means = [res[k]["cellgemma_pearson_mean"] for k, *_ in SETUPS]
    n_genes = {amp[k]["n_genes"] for k in amp}
    assert len(n_genes) == 1, "Gene universe differs across setups"
    n_oscc = len(cells["oscc"])
    n_perio = len(cells["perio"])
    perio_donors = sorted({c["donor"] for c in cells["perio"] if c["donor"]})

    return {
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
        "peak_ratio": {k: round(v, 2) for k, v in peak_ratio.items()},
        "p99_ratio": {k: round(v, 2) for k, v in p99_ratio.items()},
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
        ("Tissue", "Oral biopsy tissue", "OSCC front | perio pocket"),
        ("Capture", "Droplet scRNA-seq", f"{d['n_genes']} genes per cell"),
        ("Encode", "CellGemma E4B, Stage 1", "signed +UP / -DOWN tokens"),
        ("Decode", "Stage 2 decoder", ".safetensors MLP, 4 atlases"),
        ("Falsify", "Popperian gate", f"Delta_0 + {d['n_perm']}x permutation"),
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
        s.append(f'<ellipse cx="{ox + cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{p["danger"]}" fill-opacity="0.78"/>')
        s.append(f'<circle cx="{ox + cx - 3}" cy="{cy - 1}" r="2" fill="{p["panel"]}" fill-opacity="0.8"/>')
        s.append(f'<circle cx="{ox + cx + 4}" cy="{cy + 2}" r="1.6" fill="{p["panel"]}" fill-opacity="0.8"/>')
    # Periodontal pocket: tooth root and inflamed gingiva (x 146..216)
    s.append(f'<path d="M{ox + 176} 52 L{ox + 216} 52 L{ox + 216} 220 L{ox + 194} 220 C{ox + 190} 180 {ox + 184} 120 {ox + 176} 52 Z" '
             f'fill="{p["tooth"]}" stroke="{p["toothline"]}" stroke-width="1.2"/>')
    s.append(f'<path d="M{ox + 146} 70 C{ox + 160} 70 {ox + 168} 84 {ox + 172} 100 L{ox + 180} 132 '
             f'C{ox + 170} 132 {ox + 166} 116 {ox + 164} 104 L{ox + 146} 104 Z" fill="{p["epi"]}"/>')
    s.append(f'<path d="M{ox + 172} 100 L{ox + 180} 132" stroke="{p["danger"]}" stroke-width="1.4" stroke-dasharray="2 2"/>')
    for (cx, cy, col) in [(152, 118, "accent2"), (160, 134, "accent"), (150, 150, "accent2"), (166, 152, "slate"),
                          (156, 170, "accent"), (170, 176, "accent2"), (152, 192, "slate"), (166, 200, "accent2")]:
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
    pills = [("+MMP1", "accent2"), ("-CDH1", "danger"), ("+CXCL13", "accent2")]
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
    s.append(_t(ox + 14, 184, f"decoded {float(d['amp_cg']):.2f}", p, size=10.5, fill="ink2", mono=True))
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
    s.append(_t(ox + 14, 154, f"CG {cg:.3f}", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 86}" y="146" width="{cg * scale:.1f}" height="9" rx="2" fill="{p["accent"]}"/>')
    s.append(_t(ox + 14, 174, f"D0 {d0:.3f}", p, size=10.5, fill="ink2", mono=True))
    s.append(f'<rect x="{ox + 86}" y="166" width="{d0 * scale:.1f}" height="9" rx="2" fill="{p["slate"]}"/>')
    s.append(_t(ox + 14, 202, "Delta_0 wins on parse", p, size=10.5, weight=600, fill="danger", mono=True))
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
    out.append(_t(48, 126, "Can a single-cell foundation model predict how oral cancer and periodontitis cells shift? "
                  "CellGemma E4B on primary human biopsies.", p, size=14.5, fill="ink2"))
    out.append(_t(w - 48, 62, "Dr. Roi Castrellon, DDS", p, size=12.5, weight=600, fill="ink2", anchor="end"))
    out.append(f'<line x1="48" y1="148" x2="{w - 48}" y2="148" stroke="{p["line"]}"/>')
    out.append(schematic_svg(p, d, x0=24, y0=156))
    kpis = [
        ("Stage 1 gene-ranking signal", f"p = {d['perm_p']}", f"{d['perm_beaten']}/{d['n_perm']} permutations beaten, 4/4 setups", "accent"),
        ("Stage 2 vs Delta_0 (parse)", f"{d['parse_cg']} vs {d['parse_d0']}", "Delta_0 wins: in vitro domain shift", "danger"),
        ("Amplitude compression (OSCC tahoe)", d["amp_ratio"], f"peak {d['amp_true']} biopsy vs {d['amp_cg']} decoded", "warn"),
        ("Evaluated human cohort", f"{d['n_cells']} cells", f"{d['tokens']} cached tokens, {d['gpu_watts']} W local GPU", "ink"),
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
    out.append(_t(40, 68, f"Signed axis over all {d['n_genes']} genes. Whiskers: 95% bootstrap CI over cells. "
                  f"Permutation null p = {d['perm_p']} in every setup.", p, size=12.5, fill="muted"))
    # legend
    out.append(f'<circle cx="46" cy="92" r="6" fill="{p["accent"]}"/>')
    out.append(_t(58, 96, "CellGemma E4B (mean, 95% CI)", p, size=12, fill="ink2"))
    out.append(f'<rect x="268" y="86" width="12" height="12" rx="2" fill="none" stroke="{p["muted"]}" stroke-width="2"/>')
    out.append(_t(288, 96, "Delta_0 (decoder mean shift, zero cell-specific change)", p, size=12, fill="ink2"))
    pl, pr = 260, 800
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
    out.append(_t(pr + 136, top - 20, "Delta_0", p, size=11, weight=600, fill="muted", mono=True))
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
        out.append(_t(pr + 136, y + 8, f"{d0:.4f}", p, size=12.5, weight=600, fill="muted", mono=True))
        out.append(_t(pr + 210, y + 8, "CG ahead" if win else "D0 ahead", p, size=11, weight=600,
                      fill="accent" if win else "danger", mono=True))
    out.append("</svg>\n")
    return "\n".join(out)


def build_fig2_svg(data: dict[str, Any], d: dict[str, Any], theme: str) -> str:
    p = PALETTES[theme]
    w, h = 1248, 380
    out = _svg_open(w, h, data["dataset_sha256"], "Figure 2. Biopsy to falsification pipeline", p)
    out.append(_t(40, 44, "Figure 2. From oral biopsy to Popperian falsification", p, size=18, weight=700))
    out.append(_t(40, 68, "Stage 1 CellGemma E4B emits signed gene tokens; Stage 2 in vitro decoders turn them into a "
                  f"{d['n_genes']}-gene log-expression delta; two nulls try to refute it.", p, size=12.5, fill="muted"))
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
        "## The 15-second answer",
        "",
        f"I asked whether `{data['exact_model_id']}` can predict how real human oral cells shift in disease, with no fine-tuning, "
        f"on primary oral squamous cell carcinoma (`GSE103322`, p-EMT malignant cells) and severe periodontitis (`GSE164241`, `PTPRC+` gingival leukocytes). "
        "The answer splits in two:",
        "",
        f"1. **Stage 1 passes.** The gene tokens CellGemma emits are not random: they beat {d['perm_beaten']} of {d['n_perm']} gene-shuffle permutations "
        f"(`p = {d['perm_p']}`) in {d['n_setups_pass_perm']} of 4 setups and recover recognisable oral biology.",
        f"2. **Stage 2 fails as a quantitative predictor.** Decoded per-cell Pearson r stays between `{d['r_min']}` and `{d['r_max']}` (r squared at most `{d['r2_max']}`). "
        f"On `parse`, the do-nothing `Delta_0` control (`{d['parse_d0']}`) beats CellGemma (`{d['parse_cg']}`); on the other three setups CellGemma leads by only "
        f"`{d['win_margin_min']}` to `{d['win_margin_max']}`. Decoded amplitudes are compressed up to {d['amp_ratio']} versus the biopsy "
        f"(peak `{d['amp_true']}` versus `{d['amp_cg']}`, OSCC `tahoe`).",
        "",
        "**Who is this for, and what input does it need?** Translational oral oncology and periodontal drug-discovery teams. "
        f"The input is sequenced single-cell RNA (`scRNA-seq`, {d['n_genes']} genes per cell) from a biopsy or gingival tissue sample. "
        "It is not a chairside camera, saliva strip, or diagnostic device.",
        "",
        "## Stage 1 biology recovered from cached tokens",
        "",
        "Counts are cells whose exported signed tokens contain the marker in the stated direction.",
        "",
        "| Cohort | Marker | Direction | Cells |",
        "| :--- | :--- | :---: | ---: |",
    ]
    names = {"oscc": "GSE103322 OSCC", "perio": "GSE164241 Periodontitis"}
    for cohort, rows in d["recurrence"].items():
        for row in rows:
            sign = "+UP" if row["dir"] == "up" else "-DOWN"
            lines.append(f"| {names[cohort]} | `{row['gene']}` | `{sign}` | {row['n']} / {row['of']} |")
    lines += [""]
    lines += ["## Pipeline", ""]
    lines += _picture("fig2_stage1_stage2_architecture", "Five-stage pipeline from oral biopsy to falsification gate")
    lines += [
        "",
        "## Live benchmark results",
        "",
        "| Cohort | Decoder | Cells | CellGemma r (95% CI) | Delta_0 r | Top-100 DEG r (CG / D0) | Donor-level r (mean, range) | Perm p |",
        "| :--- | :--- | ---: | :---: | ---: | :---: | :---: | ---: |",
    ]
    for key, cohort, _short, dec in SETUPS:
        r = res[key]
        dl = r.get("donor_level")
        donor = (f"`{dl['donor_pearson_mean']:.4f}` (`{dl['donor_pearson_min']:.4f}` to `{dl['donor_pearson_max']:.4f}`, N = {dl['n_donors']})"
                 if dl else "not tracked")
        lo, hi = r["cellgemma_pearson_ci95"]
        lines.append(
            f"| {cohort} | `{dec}` | {r['n_cells']} | `{r['cellgemma_pearson_mean']:.4f}` (`{lo:.4f}` to `{hi:.4f}`) | "
            f"`{r['delta_0_pearson_mean']:.4f}` | `{r['cellgemma_top100_deg_pearson']:.4f}` / `{r['delta_0_top100_deg_pearson']:.4f}` | "
            f"{donor} | `{r['residual_perm_p_value']:.4f}` |"
        )
    lines += [""]
    lines += _picture("fig1_cohort_vs_null", "CellGemma E4B versus Delta_0 with 95% confidence intervals")
    lines += [
        "",
        "## Glossary",
        "",
        f"- **Pearson r:** agreement between the predicted and the true {d['n_genes']}-gene log-expression delta (1 is perfect, 0 is no linear agreement).",
        "- **Delta_0:** the do-nothing control. It emits zero gene tokens, so the decoder returns only its average training shift. A model must beat it to justify its compute.",
        f"- **Perm p:** CellGemma's gene names are shuffled {d['n_perm']} times; `p = (k + 1) / (n + 1)` where `k` counts shuffles that score at least as well.",
        "- **sciplex, tahoe:** Stage 2 decoders trained on in vitro epithelial cancer drug screens (paired with OSCC).",
        "- **dong, parse:** Stage 2 decoders trained on in vitro PBMC cytokine stimulation (paired with periodontitis).",
        "",
        "## Red-team audit and limitations",
        "",
        f"1. **Donor pseudoreplication.** The {d['n_perio']} periodontitis input cells come from {len(d['perio_donors'])} healthy donors "
        f"({', '.join(d['perio_donors'])}), 20 cells each. Cell-level bootstrap intervals understate donor-level variance; the studio plots every donor separately.",
        "2. **Out-of-distribution domain shift.** All four decoders learned 24-hour in vitro perturbations, not chronic in vivo disease states. "
        f"Peak amplitude compression spans {d['amp_peak_min']} to {d['amp_peak_max']} across setups ({d['amp_p99_min']} to {d['amp_p99_max']} at the 99th percentile).",
        "3. **Compositional confounding.** The periodontitis target delta compares unpaired healthy and diseased leukocyte pools, so it mixes cell-type proportion shifts with cell-intrinsic change.",
        f"4. **Correlation dilution and token horizon.** Correlations run over all {d['n_genes']} genes, and `max_completion_tokens = {data['max_completion_tokens']}` caps Stage 1 at roughly 128 signed tokens per cell.",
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
        donor = f"{dl['donor_pearson_min']:.4f} to {dl['donor_pearson_max']:.4f}" if dl else "not tracked"
        win = r["beats_delta_0_pearson"]
        rows.append(
            "<tr>"
            f'<th scope="row"><span class="cell-cohort">{short}</span><span class="cell-dec">{dec}</span></th>'
            f'<td class="num">{r["n_cells"]}</td>'
            f'<td class="num strong">{r["cellgemma_pearson_mean"]:.4f}</td>'
            f'<td class="num muted">{lo:.4f} to {hi:.4f}</td>'
            f'<td class="num">{r["delta_0_pearson_mean"]:.4f}</td>'
            f'<td class="num {"pos" if win else "neg"}">{margin:+.4f}</td>'
            f'<td class="num">{r["cellgemma_spearman_mean"]:.4f} / {r["delta_0_spearman_mean"]:.4f}</td>'
            f'<td class="num">{r["cellgemma_top100_deg_pearson"]:.4f} / {r["delta_0_top100_deg_pearson"]:.4f}</td>'
            f'<td class="num">{r["directional_concordance"]:.3f}</td>'
            f'<td class="num">{r["mae"]:.4f}</td>'
            f'<td class="num">{donor}</td>'
            f'<td class="num">{r["residual_perm_p_value"]:.4f}</td>'
            f'<td><span class="verdict {"pass" if win else "fail"}">{"CellGemma ahead" if win else "Delta_0 ahead"}</span></td>'
            "</tr>"
        )
    return "\n".join(rows)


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
    ot_source = payload["opentargets"][0].get("source", "OpenTargets")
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
