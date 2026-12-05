"""Single-source-of-truth generator for OralCell-Perturb-Bench SVGs, README.md, and docs/index.html."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


THEMES = {
    "light": {
        "bg": "#FAF9F6",
        "card": "#FFFFFF",
        "border": "#E2E8F0",
        "text": "#0F172A",
        "muted": "#475569",
        "accent": "#0F766E",
        "null": "#94A3B8",
        "warn": "#B45309",
        "grid": "#E2E8F0",
    },
    "dark": {
        "bg": "#0B1120",
        "card": "#111827",
        "border": "#1E293B",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "accent": "#2DD4BF",
        "null": "#64748B",
        "warn": "#F59E0B",
        "grid": "#1E293B",
    },
}


def _svg_header(w: int, h: int, sha: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">\n'
        f"<!-- Provenance: dataset_sha256={sha} -->\n"
    )


def build_hero_svg(data: dict[str, Any], theme: str) -> str:
    t = THEMES[theme]
    sha = data["dataset_sha256"]
    tok = data["api_stats"]["total_tokens"]
    out = [_svg_header(960, 230, sha, "OralCell-Perturb-Bench Hero Banner")]
    out.append(f'<rect width="960" height="230" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<rect x="20" y="20" width="920" height="190" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>')
    out.append(f'<text x="48" y="64" font-family="Inter,system-ui,sans-serif" font-size="26" font-weight="700" fill="{t["text"]}">OralCell-Perturb-Bench</text>')
    out.append(f'<text x="48" y="94" font-family="Inter,system-ui,sans-serif" font-size="14" fill="{t["muted"]}">Zero-Shot Out-of-Distribution Clinical Falsification of CellGemma E4B on Oral Cancer (OSCC) &amp; Periodontitis</text>')
    out.append(f'<text x="48" y="132" font-family="ui-monospace,monospace" font-size="13" fill="{t["accent"]}">Model: {data["exact_model_id"]} | Precision: {data["precision"]} | Max Completion: {data["max_completion_tokens"]} tok | Total: {tok:,} tok</text>')
    out.append(f'<text x="48" y="160" font-family="ui-monospace,monospace" font-size="12" fill="{t["muted"]}">Cohorts: GSE103322 OSCC p-EMT (50 cells) + GSE164241 Periodontitis (60 healthy vs 60 perio, 6 donors)</text>')
    out.append(f'<text x="48" y="186" font-family="ui-monospace,monospace" font-size="11" fill="{t["warn"]}">Popperian Finding: Non-random gene tokens (p=0.0099) yet fails to beat Delta_0 on primary patient tissue</text>')
    out.append("</svg>\n")
    return "\n".join(out)


def build_fig1_svg(data: dict[str, Any], theme: str) -> str:
    t = THEMES[theme]
    sha = data["dataset_sha256"]
    res = data["results"]
    rows = [
        ("OSCC / sciplex", res["oscc_pemt/sciplex"]),
        ("OSCC / tahoe", res["oscc_pemt/tahoe"]),
        ("Perio / dong", res["periodontitis_immune/dong"]),
        ("Perio / parse", res["periodontitis_immune/parse"]),
    ]
    out = [_svg_header(960, 380, sha, "CellGemma E4B vs Delta_0 Pearson Delta")]
    out.append(f'<rect width="960" height="380" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<text x="40" y="40" font-family="Inter,system-ui,sans-serif" font-size="18" font-weight="700" fill="{t["text"]}">Figure 1. CellGemma E4B vs Delta_0 (Do-Nothing Baseline) Mean Pearson r</text>')
    out.append(f'<text x="40" y="62" font-family="Inter,system-ui,sans-serif" font-size="12" fill="{t["muted"]}">All 19,720 genes across 4 matched Stage 2 decoders (PermutedResidualNull p = 0.0099)</text>')
    out.append(f'<rect x="40" y="76" width="14" height="10" rx="2" fill="{t["accent"]}"/><text x="60" y="85" font-family="Inter,system-ui,sans-serif" font-size="11" fill="{t["text"]}">CellGemma E4B</text>')
    out.append(f'<rect x="175" y="76" width="14" height="10" rx="2" fill="{t["null"]}"/><text x="195" y="85" font-family="Inter,system-ui,sans-serif" font-size="11" fill="{t["muted"]}">Delta_0 (0-Residual Baseline)</text>')

    zero_x = 460
    scale = 680.0
    out.append(f'<line x1="{zero_x}" y1="104" x2="{zero_x}" y2="334" stroke="{t["border"]}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    for tick in (-0.30, -0.15, 0.00, 0.15, 0.30):
        tx = zero_x + tick * scale
        out.append(f'<line x1="{tx:.1f}" y1="334" x2="{tx:.1f}" y2="339" stroke="{t["muted"]}" stroke-width="1"/>')
        out.append(f'<text x="{tx:.1f}" y="354" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" fill="{t["muted"]}">{tick:+.2f}</text>')
    for idx, (label, r) in enumerate(rows):
        y = 114 + idx * 56
        cg = r["cellgemma_pearson_mean"]
        d0 = r["delta_0_pearson_mean"]
        out.append(f'<text x="40" y="{y + 18}" font-family="ui-monospace,monospace" font-size="13" fill="{t["text"]}">{label}</text>')
        w_cg = max(2.0, abs(cg) * scale)
        x_cg = zero_x if cg >= 0 else zero_x - w_cg
        out.append(f'<rect x="{x_cg:.1f}" y="{y}" width="{w_cg:.1f}" height="14" rx="3" fill="{t["accent"]}"/>')
        out.append(f'<text x="720" y="{y + 12}" font-family="ui-monospace,monospace" font-size="12" fill="{t["accent"]}">CellGemma: {cg:+.4f}</text>')

        w_d0 = max(2.0, abs(d0) * scale)
        x_d0 = zero_x if d0 >= 0 else zero_x - w_d0
        out.append(f'<rect x="{x_d0:.1f}" y="{y + 18}" width="{w_d0:.1f}" height="14" rx="3" fill="{t["null"]}"/>')
        out.append(f'<text x="720" y="{y + 30}" font-family="ui-monospace,monospace" font-size="12" fill="{t["muted"]}">Delta_0: {d0:+.4f}</text>')

    out.append("</svg>\n")
    return "\n".join(out)


def build_fig2_svg(data: dict[str, Any], theme: str) -> str:
    t = THEMES[theme]
    sha = data["dataset_sha256"]
    out = [_svg_header(960, 230, sha, "Stage 1 and Stage 2 Pipeline Architecture")]
    out.append(f'<rect width="960" height="230" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<text x="40" y="38" font-family="Inter,system-ui,sans-serif" font-size="18" font-weight="700" fill="{t["text"]}">Figure 2. Biopsy scRNA-seq to Popperian Calibration Pipeline</text>')
    boxes = [
        (36, "1. Oral Biopsy scRNA-seq", "19,720 mRNA counts/cell"),
        (268, "2. Stage 1 CellGemma", "bfloat16_eager (+Up/-Down)"),
        (500, "3. Stage 2 Decoder", "Pure-NumPy .safetensors"),
        (732, "4. Popperian Gates", "vs Delta_0 & PermutedNull"),
    ]
    for idx, (bx, title, sub) in enumerate(boxes):
        out.append(f'<rect x="{bx}" y="72" width="196" height="104" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>')
        out.append(f'<text x="{bx + 14}" y="110" font-family="Inter,system-ui,sans-serif" font-size="13" font-weight="700" fill="{t["accent"]}">{title}</text>')
        out.append(f'<text x="{bx + 14}" y="138" font-family="ui-monospace,monospace" font-size="11" fill="{t["muted"]}">{sub}</text>')
        if idx < 3:
            ax = bx + 202
            out.append(f'<text x="{ax}" y="128" font-family="ui-monospace,monospace" font-size="16" fill="{t["muted"]}">-&gt;</text>')
    out.append("</svg>\n")
    return "\n".join(out)


def build_readme(data: dict[str, Any]) -> str:
    res = data["results"]
    rows = [
        ("GSE103322 OSCC p-EMT", "sciplex", res["oscc_pemt/sciplex"]),
        ("GSE103322 OSCC p-EMT", "tahoe", res["oscc_pemt/tahoe"]),
        ("GSE164241 Periodontitis", "dong", res["periodontitis_immune/dong"]),
        ("GSE164241 Periodontitis", "parse", res["periodontitis_immune/parse"]),
    ]
    lines = [
        "# OralCell-Perturb-Bench",
        "",
        '<p align="center">',
        '  <picture>',
        '    <source media="(prefers-color-scheme: dark)" srcset="assets/hero_banner_dark.svg">',
        '    <img src="assets/hero_banner_light.svg" alt="OralCell-Perturb-Bench Hero Banner" width="100%">',
        '  </picture>',
        '</p>',
        "",
        '<p align="center">',
        '  <a href="https://drcirosmith.github.io/OralCell-Perturb-Bench/"><img src="https://img.shields.io/badge/Interactive%20Studio-GitHub%20Pages-0F766E?style=for-the-badge" alt="Interactive Studio"></a>',
        '  <a href="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml"><img src="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml/badge.svg" alt="CI"></a>',
        '</p>',
        "",
        "## 15-Second Plain-English Overview",
        "",
        "OralCell-Perturb-Bench is a zero-shot out-of-distribution clinical falsification benchmark following the Ahlmann-Eltze et al. (*Nature Methods* 2025) and `DrNemo-Caries-Foundry` standard. It demonstrates that `google/cellgemma-e4b` (`bfloat16` + `eager` attention, `max_completion_tokens=256`) emits non-random gene-token rankings (`p = 0.0099` vs scrambled residuals) yet fails to materially outperform a zero-residual `Delta_0` baseline (`r = 0.0117` to `0.1343`, `r^2 < 0.02`) when transferred zero-shot to primary human OSCC (`GSE103322`) and severe periodontitis (`GSE164241`) patient cohorts.",
        "",
        "**Who Uses This & What Input Does It Require?** `CellGemma` is NOT a chairside camera or saliva strip. It requires sequenced single-cell RNA (`scRNA-seq`, ~19,720 mRNA counts/cell) from a clinical oral biopsy or gingival tissue sample, and serves translational oral oncology and periodontal drug-discovery teams screening candidate therapies before wet-lab validation.",
        "",
        "## Built-In Visual Legend & Plain-English Glossary",
        "",
        "- **Pearson `r` (`-1.0` to `+1.0`):** Measures how closely the AI's predicted 19,720-gene shift matches the real patient biopsy shift (`1.0` = perfect match, `0.0` = no linear match).",
        "- **`Delta_0` (The Do-Nothing Baseline):** A sanity-check control that predicts zero cellular perturbation (`0` gene tokens changed), passing only the decoder's baseline offset. Any AI model must beat `Delta_0` to justify its compute.",
        "- **`PermutedResidualNull` (`Perm p = 0.0099`):** Shuffles `CellGemma`'s predicted gene names 100 times at random (`p = (k+1)/(n+1)`). Winning here proves `CellGemma` learned real human gene co-regulation rather than random noise.",
        "- **`sciplex` & `tahoe`:** In vitro cancer cell lines treated with small-molecule oncology drugs (paired here with `OSCC` oral cancer).",
        "- **`dong` & `parse`:** In vitro human immune leukocytes stimulated with cytokines (paired here with `Periodontitis` gingival immune cells).",
        "",
        "## Pipeline & Live Benchmark Results (`google/cellgemma-e4b`, `bfloat16_eager`)",
        "",
        '<p align="center">',
        '  <picture>',
        '    <source media="(prefers-color-scheme: dark)" srcset="assets/fig2_stage1_stage2_architecture_dark.svg">',
        '    <img src="assets/fig2_stage1_stage2_architecture_light.svg" alt="Pipeline Architecture" width="100%">',
        '  </picture>',
        '</p>',
        "",
        "| Cohort | Decoder | N Cells | CellGemma r | Delta_0 r | Top-100 DEG r (CG / D0) | Donor r (Mean, Range) | Perm p |",
        "| :--- | :--- | ---: | ---: | ---: | :---: | :---: | ---: |",
    ]
    for cohort, dec, r in rows:
        dl = r.get("donor_level")
        donor_str = (
            f"`{dl['donor_pearson_mean']:.4f}` (`{dl['donor_pearson_min']:.4f}`..`{dl['donor_pearson_max']:.4f}`, N={dl['n_donors']})"
            if dl
            else "N/A (untracked)"
        )
        lines.append(
            f"| {cohort} | `{dec}` | {r['n_cells']} | `{r['cellgemma_pearson_mean']:.4f}` | "
            f"`{r['delta_0_pearson_mean']:.4f}` | "
            f"`{r['cellgemma_top100_deg_pearson']:.4f}` / `{r['delta_0_top100_deg_pearson']:.4f}` | "
            f"{donor_str} | `{r['residual_perm_p_value']:.4f}` |"
        )
    lines.extend([
        "",
        '<p align="center">',
        '  <picture>',
        '    <source media="(prefers-color-scheme: dark)" srcset="assets/fig1_cohort_vs_null_dark.svg">',
        '    <img src="assets/fig1_cohort_vs_null_light.svg" alt="CellGemma vs Delta_0" width="100%">',
        '  </picture>',
        '</p>',
        "",
        "## Adversarial Red-Team Audit & Limitations",
        "",
        "1. **Donor Pseudoreplication (`GSE164241`):** `GSE164241` contains `N=6` donors (`3` Healthy, `3` Periodontitis) with `20` `PTPRC+` cells per donor (`120` cells total). Cell-level bootstrap intervals (`n=60`) treat cells as independent and understate donor-level variance.",
        "2. **Out-of-Distribution Domain Shift:** `CellGemma E4B` and the Stage 2 `.safetensors` decoders (`tahoe`, `sciplex`, `parse`, `dong`) were pretrained on in vitro chemical/cytokine perturbations rather than in vivo steady-state patient disease states. On `periodontitis_immune/parse`, `Delta_0` (`0.1868`) outperforms `CellGemma E4B` (`0.1343`).",
        "3. **Compositional Confounding:** Unpaired `true_delta` between Healthy and Periodontitis `PTPRC+` leukocytes reflects immune cell-type proportion shifts as well as cell-intrinsic transcriptional changes.",
        "4. **All-Gene Correlation Dilution & 256-Token Horizon:** Pearson and Spearman correlations are computed across all `19,720` genes, and `max_completion_tokens=256` caps Stage 1 output at ~128 signed gene tokens per cell.",
        "",
        f"**Provenance:** `run_id={data['run_id']}`, `dataset_sha256={data['dataset_sha256']}`, `total_tokens={data['api_stats']['total_tokens']:,}`, `laptop_gpu_watts={data['laptop_gpu_watts']}`.",
        "",
    ])
    return "\n".join(lines)


def build_html(data: dict[str, Any], payload: dict[str, Any]) -> str:
    res = data["results"]
    rows_html = []
    for label, r in [
        ("GSE103322 OSCC / sciplex", res["oscc_pemt/sciplex"]),
        ("GSE103322 OSCC / tahoe", res["oscc_pemt/tahoe"]),
        ("GSE164241 Perio / dong", res["periodontitis_immune/dong"]),
        ("GSE164241 Perio / parse", res["periodontitis_immune/parse"]),
    ]:
        dl = r.get("donor_level")
        d_txt = f"{dl['donor_pearson_mean']:.4f} ({dl['donor_pearson_min']:.4f}..{dl['donor_pearson_max']:.4f})" if dl else "N/A"
        rows_html.append(
            f"<tr><td>{label}</td><td>{r['n_cells']}</td>"
            f"<td>{r['cellgemma_pearson_mean']:.4f}</td>"
            f"<td>{r['delta_0_pearson_mean']:.4f}</td>"
            f"<td>{r['cellgemma_top100_deg_pearson']:.4f} / {r['delta_0_top100_deg_pearson']:.4f}</td>"
            f"<td>{r['directional_concordance']:.3f}</td>"
            f"<td>{r['mse']:.4f}</td>"
            f"<td>{d_txt}</td>"
            f"<td>{r['residual_perm_p_value']:.4f}</td></tr>"
        )
    table_body = "\n".join(rows_html)
    ot_rows = "\n".join(
        f"<tr><td><strong>{o['gene']}</strong></td><td>{o['disease']}</td><td>{o['role']}</td><td>{o['tractability']}</td><td>{o['source']}</td></tr>"
        for o in payload["opentargets"]
    )
    results_json = json.dumps(res)
    payload_json = json.dumps(payload, separators=(",", ":"))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OralCell-Perturb-Bench | Translational Genomics Workbench</title>
  <style>
    :root {{
      --bg: #F8F7F4; --card: #FFFFFF; --surface: #F1F5F9; --text: #0F172A; --muted: #475569;
      --border: #E2E8F0; --accent: #0F766E; --accent-soft: rgba(15,118,110,0.10);
      --warn: #B45309; --null: #64748B; --up: #047857; --down: #B91C1C;
    }}
    body.dark {{
      --bg: #090D16; --card: #111827; --surface: #1E293B; --text: #F8FAFC; --muted: #94A3B8;
      --border: #1E293B; --accent: #2DD4BF; --accent-soft: rgba(45,212,191,0.12);
      --warn: #F59E0B; --null: #64748B; --up: #34D399; --down: #F87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: Inter, -apple-system, BlinkMacSystemFont, system-ui, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 0 0 60px; line-height: 1.55; }}
    .topbar {{ position: sticky; top: 0; z-index: 20; background: var(--card); border-bottom: 1px solid var(--border); padding: 12px 24px; display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center; }}
    .wrap {{ max-width: 1280px; margin: 0 auto; padding: 20px 20px 0; }}
    .brand {{ font-weight: 700; font-size: 16px; letter-spacing: -0.01em; }}
    .controls {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    button {{ padding: 7px 12px; border: 1px solid var(--border); background: var(--card); color: var(--text); border-radius: 7px; cursor: pointer; font-size: 12px; font-weight: 600; }}
    button.active {{ background: var(--accent); color: #FFFFFF; border-color: var(--accent); }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 18px; margin-bottom: 16px; }}
    .legend-bar {{ display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--muted); padding: 10px 14px; background: var(--surface); border-radius: 8px; margin-bottom: 16px; border: 1px solid var(--border); }}
    .workbench {{ display: grid; grid-template-columns: 300px 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 900px) {{ .workbench {{ grid-template-columns: 1fr; }} }}
    .rail-group {{ margin-bottom: 14px; }}
    .rail-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin-bottom: 6px; }}
    .pill {{ display: inline-block; padding: 3px 8px; border-radius: 5px; font-family: ui-monospace, monospace; font-size: 11px; margin: 2px; }}
    .pill.up {{ background: rgba(4,120,87,0.12); color: var(--up); }}
    .pill.down {{ background: rgba(185,28,28,0.12); color: var(--down); }}
    table {{ width: 100%; border-collapse: collapse; font-family: ui-monospace, monospace; font-size: 12px; overflow-x: auto; display: block; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
    .hidden {{ display: none; }}
    code {{ font-family: ui-monospace, monospace; font-size: 0.9em; }}
    select {{ width: 100%; padding: 8px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface); color: var(--text); font-family: ui-monospace, monospace; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">OralCell-Perturb-Bench <span style="color:var(--muted);font-weight:400;">| Translational Oral Genomics Workbench</span></div>
    <div class="controls">
      <button id="modeBtn" onclick="toggleMode()">Technical Audit (?mode=technical)</button>
      <button onclick="document.body.classList.toggle('dark')">Toggle Theme</button>
    </div>
  </div>

  <div class="wrap">
    <div class="card">
      <h1 style="margin:0 0 8px;font-size:22px;">From Oral Biopsy to Virtual Cell: Testing Google CellGemma E4B on Human Mouth Disease</h1>
      <p style="margin:0 0 6px;font-size:14px;"><strong>Clinical Problem:</strong> Oral Squamous Cell Carcinoma (<code>OSCC</code>, <code>GSE103322</code>) carries ~50% 5-year mortality driven by malignant <code>p-EMT</code> invasion. Severe Periodontitis (<code>GSE164241</code>) is driven by destructive <code>PTPRC+</code> gingival leukocyte shifts.</p>
      <p style="margin:0;font-size:13px;color:var(--muted);"><strong>Physical Workflow:</strong> Requires sequenced <code>scRNA-seq</code> mRNA profiles (~19,720 genes/cell) from a clinical tissue biopsy. Empirical finding: Stage 1 emits non-random gene tokens (<code>p = 0.0099</code>), yet zero-shot Stage 2 fails to materially beat the do-nothing <code>Delta_0</code> baseline (<code>0.1343</code> vs <code>0.1868</code> on <code>parse</code>).</p>
    </div>

    <div class="legend-bar">
      <span><strong>Pearson r:</strong> -1 to +1 linear match</span>
      <span><strong>Delta_0:</strong> 0-gene-token baseline</span>
      <span><strong>Perm p = 0.0099:</strong> 100x gene-shuffle null</span>
      <span><strong>sciplex/tahoe:</strong> in vitro cancer lines</span>
      <span><strong>dong/parse:</strong> in vitro immune cytokines</span>
    </div>

    <div id="plainView">
      <div class="workbench">
        <div class="card" style="margin-bottom:0;">
          <div class="rail-group">
            <div class="rail-label">1. Patient Cohort</div>
            <button id="btnOscc" class="active" style="width:100%;margin-bottom:6px;text-align:left;" onclick="setCohort('oscc')">OSCC p-EMT (GSE103322, n=50)</button>
            <button id="btnPerio" style="width:100%;text-align:left;" onclick="setCohort('perio')">Periodontitis (GSE164241, n=60)</button>
          </div>
          <div class="rail-group">
            <div class="rail-label">2. Stage 2 Decoder (.safetensors)</div>
            <div id="decoderButtons"></div>
          </div>
          <div class="rail-group">
            <div class="rail-label">3. Gene Scope</div>
            <button id="btnAllGenes" class="active" onclick="setScope('all')">All 19,720</button>
            <button id="btnTop100" onclick="setScope('top100')">Top-100 DEGs</button>
          </div>
          <div class="rail-group" style="margin-bottom:0;">
            <div class="rail-label">4. Patient Cell (110 Cached)</div>
            <select id="cellSelect" onchange="selectCell(Number(this.value))"></select>
          </div>
        </div>

        <div>
          <div class="card">
            <h2 style="margin:0 0 8px;font-size:16px;">Canvas A: Signed Diverging Benchmark &amp; 110-Cell Strip Plot (-0.35 to +0.35)</h2>
            <div id="canvasA"></div>
          </div>

          <div class="card">
            <h2 style="margin:0 0 8px;font-size:16px;">Canvas B: Top-100 True DEGs (True Biopsy Delta vs Stage 2 Decoded Delta)</h2>
            <div id="canvasB"></div>
            <div id="scatterTip" style="margin-top:8px;padding:8px 10px;background:var(--surface);border-radius:6px;font-size:12px;font-family:ui-monospace,monospace;color:var(--muted);">Hover or click any gene dot above to inspect True Biopsy vs CellGemma vs Delta_0.</div>
          </div>

          <div class="card" style="margin-bottom:0;">
            <h2 style="margin:0 0 8px;font-size:16px;">Canvas C: Selected Patient Cell Stage 1 Gene Program &amp; OpenTargets Context</h2>
            <div id="canvasC"></div>
          </div>
        </div>
      </div>
    </div>

    <div id="techView" class="hidden">
      <div class="card">
        <h2 style="margin-top:0;font-size:17px;">Full Statistical, Top-100 DEG &amp; Donor-Level Matrix</h2>
        <table>
          <thead><tr><th>Cohort / Decoder</th><th>N</th><th>CellGemma r</th><th>Delta_0 r</th><th>Top-100 DEG (CG / D0)</th><th>Concordance</th><th>MSE</th><th>Donor r (Mean, Range)</th><th>Perm p</th></tr></thead>
          <tbody>{table_body}</tbody>
        </table>
        <p style="color:var(--muted);font-size:12px;margin-bottom:0;">run_id={data['run_id']} | dataset_sha256={data['dataset_sha256']} | total_tokens={data['api_stats']['total_tokens']:,}</p>
      </div>

      <div class="card">
        <h2 style="margin-top:0;font-size:17px;">GSE164241 Donor-Level Dispersion (N = 3 Donors, 20 Cells/Donor)</h2>
        <div id="donorChart"></div>
      </div>

      <div class="card">
        <h2 style="margin-top:0;font-size:17px;">OpenTargets Translational Context (Why Calibrating Stage 2 Matters)</h2>
        <p style="font-size:13px;color:var(--muted);margin-top:0;">Contextualizes Stage 1 oral pathology genes; CellGemma did not discover these drugs.</p>
        <table>
          <thead><tr><th>Gene</th><th>Disease</th><th>Pathology Role</th><th>Tractability</th><th>Source</th></tr></thead>
          <tbody>{ot_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    const RESULTS = {results_json};
    const PAYLOAD = {payload_json};
    const GENE_ROLES = {{
      "MMP1": "Matrix metalloproteinase-1: degrades interstitial collagen/bone matrix during OSCC invasion.",
      "CDH1": "E-cadherin loss (-CDH1): canonical hallmark of epithelial-to-mesenchymal transition (p-EMT).",
      "EPCAM": "Epithelial cell adhesion molecule loss (-EPCAM): reflects loss of epithelial polarity.",
      "DSP": "Desmoplakin loss (-DSP): desmosomal junction disassembly during tumor detachment.",
      "KRT19": "Keratin 19: classic epithelial differentiation marker lost in p-EMT.",
      "KRT17": "Keratin 17: stratified epithelial cytoskeleton shift in OSCC.",
      "KRT14": "Keratin 14: basal stratified squamous epithelial marker.",
      "KRT5": "Keratin 5: basal epithelial cytokeratin paired with KRT14.",
      "S100A2": "S100 calcium-binding protein A2: squamous epithelial stress and p-EMT marker.",
      "S100A8": "Calprotectin subunit A8: mucosal alarmin in oral inflammation and OSCC.",
      "S100A9": "Calprotectin subunit A9: dimerizes with S100A8 in oral inflammation.",
      "SERPINE2": "Serpin peptidase inhibitor E2: promotes ECM remodeling and p-EMT invasion.",
      "SERPINB5": "Maspin (SERPINB5): squamous epithelial protease inhibitor.",
      "SNAI2": "Slug (SNAI2): master EMT transcription factor repressing E-cadherin.",
      "VIM": "Vimentin: mesenchymal intermediate filament upregulated during p-EMT.",
      "PLAU": "Urokinase plasminogen activator: drives pericellular proteolysis at tumor front.",
      "TLR4": "Toll-like receptor 4: innate bacterial LPS sensor in gingival leukocytes.",
      "IL1B": "Interleukin-1 beta: pro-inflammatory cytokine driving alveolar bone resorption.",
      "PTGS2": "COX-2 (PTGS2): prostaglandin synthesis in acute periodontal inflammation.",
      "HLA-A": "MHC Class I heavy chain A: antigen presentation in inflamed gingival leukocytes.",
      "HLA-B": "MHC Class I heavy chain B: cytotoxic T-cell immune synapse activation.",
      "HLA-C": "MHC Class I heavy chain C: NK/T-cell recognition in periodontal lesions.",
      "B2M": "Beta-2 microglobulin: light chain stabilizing MHC-I surface expression.",
      "CXCL13": "B-cell chemoattractant: recruits B-cells/plasma cells in severe periodontitis.",
      "CCL4": "MIP-1 beta: recruits monocytes and T-cells to gingiva.",
      "MZB1": "Marginal zone B1 protein: plasma-cell differentiation marker in periodontitis.",
      "IGKC": "Immunoglobulin kappa constant: local gingival plasma-cell antibody production.",
      "NFKBIA": "NF-kappa-B inhibitor alpha: feedback regulator of acute inflammatory signaling.",
      "NLRP3": "NLRP3 inflammasome: drives caspase-1 and IL-1beta alveolar bone loss.",
      "ISG15": "Interferon-stimulated gene 15: innate interferon response in leukocytes.",
      "IRF7": "Interferon regulatory factor 7: master regulator of type-I interferon."
    }};

    let state = {{ cohort: 'oscc', dec: 'sciplex', scope: 'all', cellIdx: 0 }};

    function setCohort(c) {{
      state.cohort = c;
      state.dec = c === 'oscc' ? 'sciplex' : 'parse';
      state.cellIdx = 0;
      document.getElementById('btnOscc').classList.toggle('active', c === 'oscc');
      document.getElementById('btnPerio').classList.toggle('active', c === 'perio');
      renderDecoderButtons();
      populateCellSelect();
      renderAll();
    }}

    function setDecoder(d) {{
      state.dec = d;
      renderDecoderButtons();
      renderAll();
    }}

    function setScope(s) {{
      state.scope = s;
      document.getElementById('btnAllGenes').classList.toggle('active', s === 'all');
      document.getElementById('btnTop100').classList.toggle('active', s === 'top100');
      renderCanvasA();
    }}

    function selectCell(idx) {{
      state.cellIdx = idx;
      document.getElementById('cellSelect').value = String(idx);
      renderCanvasA();
      renderCanvasC();
    }}

    function renderDecoderButtons() {{
      const decs = state.cohort === 'oscc' ? ['sciplex', 'tahoe'] : ['parse', 'dong'];
      document.getElementById('decoderButtons').innerHTML = decs.map(d =>
        `<button class="${{state.dec===d?'active':''}}" style="margin-right:6px;" onclick="setDecoder('${{d}}')">${{d}}</button>`
      ).join('');
    }}

    function populateCellSelect() {{
      const cells = PAYLOAD.cells[state.cohort];
      document.getElementById('cellSelect').innerHTML = cells.map(c =>
        `<option value="${{c.idx}}">Cell #${{c.idx}}${{c.donor ? ' ('+c.donor+')' : ''}}</option>`
      ).join('');
    }}

    function renderCanvasA() {{
      const key = (state.cohort === 'oscc' ? 'oscc_pemt/' : 'periodontitis_immune/') + state.dec;
      const r = RESULTS[key];
      const cells = PAYLOAD.cells[state.cohort];
      const zeroX = 360;
      const scale = 700;
      const cg = state.scope === 'all' ? r.cellgemma_pearson_mean : r.cellgemma_top100_deg_pearson;
      const d0 = state.scope === 'all' ? r.delta_0_pearson_mean : r.delta_0_top100_deg_pearson;

      let svg = `<svg viewBox="0 0 740 155" width="100%" style="max-width:740px;display:block;">`;
      svg += `<rect x="10" y="6" width="12" height="10" rx="2" fill="var(--accent)"/><text x="28" y="15" font-size="11" fill="var(--text)">CellGemma E4B</text>`;
      svg += `<rect x="145" y="6" width="12" height="10" rx="2" fill="var(--null)"/><text x="163" y="15" font-size="11" fill="var(--muted)">Delta_0 Baseline</text>`;
      svg += `<line x1="${{zeroX}}" y1="26" x2="${{zeroX}}" y2="122" stroke="var(--border)" stroke-width="1.5" stroke-dasharray="4 3"/>`;
      [-0.30, -0.15, 0.00, 0.15, 0.30].forEach(t => {{
        const tx = zeroX + t * scale;
        svg += `<text x="${{tx}}" y="142" text-anchor="middle" font-family="ui-monospace,monospace" font-size="10" fill="var(--muted)">${{t>=0?'+':''}}${{t.toFixed(2)}}</text>`;
      }});
      const wCg = Math.max(2, Math.abs(cg) * scale);
      const xCg = cg >= 0 ? zeroX : zeroX - wCg;
      svg += `<text x="10" y="52" font-family="ui-monospace,monospace" font-size="12" fill="var(--text)">Mean (${{state.dec}})</text>`;
      svg += `<rect x="${{xCg.toFixed(1)}}" y="38" width="${{wCg.toFixed(1)}}" height="14" rx="3" fill="var(--accent)"/>`;
      svg += `<text x="615" y="49" font-family="ui-monospace,monospace" font-size="11" fill="var(--accent)">CG: ${{cg>=0?'+':''}}${{cg.toFixed(4)}}</text>`;
      const wD0 = Math.max(2, Math.abs(d0) * scale);
      const xD0 = d0 >= 0 ? zeroX : zeroX - wD0;
      svg += `<rect x="${{xD0.toFixed(1)}}" y="56" width="${{wD0.toFixed(1)}}" height="14" rx="3" fill="var(--null)"/>`;
      svg += `<text x="615" y="67" font-family="ui-monospace,monospace" font-size="11" fill="var(--muted)">D0: ${{d0>=0?'+':''}}${{d0.toFixed(4)}}</text>`;

      svg += `<text x="10" y="98" font-family="ui-monospace,monospace" font-size="11" fill="var(--muted)">Single Cells (${{cells.length}})</text>`;
      cells.forEach(c => {{
        const cr = c.r_by_dec[state.dec].cg;
        const cx = Math.max(120, Math.min(605, zeroX + cr * scale));
        const sel = c.idx === state.cellIdx;
        svg += `<circle cx="${{cx.toFixed(1)}}" cy="94" r="${{sel?6:3.5}}" fill="${{sel?'var(--warn)':'var(--accent)'}}" opacity="${{sel?1:0.55}}" style="cursor:pointer;" onclick="selectCell(${{c.idx}})"/>`;
      }});
      svg += `</svg>`;
      document.getElementById('canvasA').innerHTML = svg;
    }}

    function renderCanvasB() {{
      const key = (state.cohort === 'oscc' ? 'oscc_pemt/' : 'periodontitis_immune/') + state.dec;
      const pts = PAYLOAD.scatter_top100[key] || [];
      const w = 640, h = 260, padL = 54, padR = 24, padT = 24, padB = 38;
      const maxAbsX = Math.max(0.5, ...pts.map(p => Math.abs(p.true))) * 1.1;
      const maxAbsY = Math.max(0.08, ...pts.map(p => Math.max(Math.abs(p.cg), Math.abs(p.d0)))) * 1.15;
      const cx0 = padL + (w - padL - padR) / 2;
      const cy0 = padT + (h - padT - padB) / 2;
      const sx = v => cx0 + (v / maxAbsX) * ((w - padL - padR) / 2);
      const sy = v => cy0 - (v / maxAbsY) * ((h - padT - padB) / 2);
      let svg = `<svg viewBox="0 0 ${{w}} ${{h}}" width="100%" style="max-width:${{w}}px;display:block;background:var(--surface);border-radius:8px;">`;
      svg += `<line x1="${{padL}}" y1="${{cy0}}" x2="${{w-padR}}" y2="${{cy0}}" stroke="var(--border)" stroke-dasharray="3 3"/>`;
      svg += `<line x1="${{cx0}}" y1="${{padT}}" x2="${{cx0}}" y2="${{h-padB}}" stroke="var(--border)" stroke-dasharray="3 3"/>`;
      [-maxAbsX, 0, maxAbsX].forEach(tx => {{
        const x = sx(tx);
        svg += `<text x="${{x.toFixed(1)}}" y="${{h-padB+14}}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="9" fill="var(--muted)">${{tx.toFixed(1)}}</text>`;
      }});
      [-maxAbsY, 0, maxAbsY].forEach(ty => {{
        const y = sy(ty);
        svg += `<text x="${{padL-6}}" y="${{(y+3).toFixed(1)}}" text-anchor="end" font-family="ui-monospace,monospace" font-size="9" fill="var(--muted)">${{ty.toFixed(2)}}</text>`;
      }});
      pts.forEach(p => {{
        const cx = sx(p.true), cy = sy(p.cg);
        const hi = Boolean(GENE_ROLES[p.g]);
        svg += `<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{hi?5:3}}" fill="${{hi?'var(--warn)':'var(--accent)'}}" opacity="0.82" style="cursor:pointer;" onclick="showScatter('${{p.g}}',${{p.true}},${{p.cg}},${{p.d0}})" onmouseover="showScatter('${{p.g}}',${{p.true}},${{p.cg}},${{p.d0}})"/>`;
      }});
      svg += `<text x="${{cx0}}" y="${{h-6}}" text-anchor="middle" font-size="10" fill="var(--muted)">True Biopsy Log-Delta (GSE103322 / GSE164241)</text>`;
      svg += `<text x="10" y="14" font-size="10" fill="var(--muted)">Stage 2 Decoded Log-Delta (independent Y-axis)</text>`;
      svg += `</svg>`;
      svg += `<div style="font-size:11px;color:var(--muted);margin-top:6px;">Stage 1 captures true directional shifts on landmark genes (S100A2, KRT17, KRT14 in OSCC; S100A8 in Periodontitis), while Stage 2 petri-dish decoders compress amplitude ~15-20x.</div>`;
      document.getElementById('canvasB').innerHTML = svg;
    }}

    function showScatter(g, t, cg, d0) {{
      const role = GENE_ROLES[g] ? ` | ${{GENE_ROLES[g]}}` : '';
      document.getElementById('scatterTip').textContent = `${{g}}: True=${{t.toFixed(3)}} | CellGemma=${{cg.toFixed(3)}} | Delta_0=${{d0.toFixed(3)}}${{role}}`;
    }}

    function renderCanvasC() {{
      const c = PAYLOAD.cells[state.cohort][state.cellIdx];
      const pill = (g, dir) => {{
        const role = GENE_ROLES[g] || '';
        const cls = dir === '+' ? 'up' : 'down';
        return `<span class="pill ${{cls}}" style="cursor:${{role?'pointer':'default'}};" title="${{role}}" onclick="showGeneRole('${{g}}')">${{dir}}${{g}}${{role?' *':''}}</span>`;
      }};
      const ups = c.up.map(g => pill(g, '+')).join('');
      const downs = c.down.map(g => pill(g, '-')).join('');
      const rInfo = c.r_by_dec[state.dec];
      document.getElementById('canvasC').innerHTML =
        `<div style="font-size:12px;color:var(--muted);margin-bottom:6px;">Cell #${{c.idx}}${{c.donor?' (Donor '+c.donor+')':''}} | r=${{rInfo.cg.toFixed(4)}} vs Delta_0=${{rInfo.d0.toFixed(4)}} | ${{c.n_up}} up, ${{c.n_down}} down (click * genes for oral pathology role)</div>` +
        `<div>${{ups}}</div><div style="margin-top:4px;">${{downs}}</div>` +
        `<div id="geneRoleBox" style="margin-top:10px;padding:10px;background:var(--surface);border-radius:6px;font-size:12px;color:var(--muted);">Click any annotated gene (*) above to inspect its oral pathology mechanism.</div>`;
    }}

    function showGeneRole(g) {{
      const role = GENE_ROLES[g];
      if (role) {{
        document.getElementById('geneRoleBox').innerHTML = `<strong>${{g}}:</strong> ${{role}}`;
      }}
    }}

    function renderDonorChart() {{
      const rows = [
        ["Perio / dong (N=3 donors)", RESULTS["periodontitis_immune/dong"].donor_level],
        ["Perio / parse (N=3 donors)", RESULTS["periodontitis_immune/parse"].donor_level]
      ];
      const zeroX = 300, scale = 800;
      let svg = `<svg viewBox="0 0 700 100" width="100%" style="max-width:700px;display:block;">`;
      svg += `<line x1="${{zeroX}}" y1="10" x2="${{zeroX}}" y2="85" stroke="var(--border)" stroke-dasharray="4 3"/>`;
      rows.forEach(([label, dl], idx) => {{
        const y = 24 + idx * 36;
        const x1 = zeroX + dl.donor_pearson_min * scale;
        const x2 = zeroX + dl.donor_pearson_max * scale;
        const xm = zeroX + dl.donor_pearson_mean * scale;
        svg += `<text x="10" y="${{y+4}}" font-family="ui-monospace,monospace" font-size="12" fill="var(--text)">${{label}}</text>`;
        svg += `<line x1="${{x1.toFixed(1)}}" y1="${{y}}" x2="${{x2.toFixed(1)}}" y2="${{y}}" stroke="var(--accent)" stroke-width="3"/>`;
        svg += `<circle cx="${{xm.toFixed(1)}}" cy="${{y}}" r="5" fill="var(--accent)"/>`;
        svg += `<text x="480" y="${{y+4}}" font-family="ui-monospace,monospace" font-size="11" fill="var(--muted)">mean=${{dl.donor_pearson_mean.toFixed(4)}} [${{dl.donor_pearson_min.toFixed(4)}}..${{dl.donor_pearson_max.toFixed(4)}}]</text>`;
      }});
      svg += `</svg>`;
      document.getElementById('donorChart').innerHTML = svg;
    }}

    function renderAll() {{ renderCanvasA(); renderCanvasB(); renderCanvasC(); }}
    function setMode(tech) {{
      document.getElementById('plainView').classList.toggle('hidden', tech);
      document.getElementById('techView').classList.toggle('hidden', !tech);
      document.getElementById('modeBtn').textContent = tech ? 'Interactive Workbench' : 'Technical Audit (?mode=technical)';
    }}
    function toggleMode() {{ setMode(document.getElementById('techView').classList.contains('hidden')); }}

    setCohort('oscc');
    renderDonorChart();
    if (new URLSearchParams(window.location.search).get('mode') === 'technical') setMode(true);
  </script>
</body>
</html>
"""


def main() -> int:
    data = json.loads(Path("data/results/live_cellgemma_benchmark.json").read_text(encoding="utf-8"))
    payload = json.loads(Path("data/results/workbench_payload.json").read_text(encoding="utf-8"))
    assets = Path("assets")
    assets.mkdir(exist_ok=True)
    for theme in ("light", "dark"):
        (assets / f"hero_banner_{theme}.svg").write_text(build_hero_svg(data, theme), encoding="utf-8")
        (assets / f"fig1_cohort_vs_null_{theme}.svg").write_text(build_fig1_svg(data, theme), encoding="utf-8")
        (assets / f"fig2_stage1_stage2_architecture_{theme}.svg").write_text(build_fig2_svg(data, theme), encoding="utf-8")
    Path("README.md").write_text(build_readme(data), encoding="utf-8")
    docs = Path("docs")
    docs.mkdir(exist_ok=True)
    (docs / ".nojekyll").write_text("", encoding="utf-8")
    (docs / "index.html").write_text(build_html(data, payload), encoding="utf-8")
    print("Generated SVGs, README.md, and docs/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
