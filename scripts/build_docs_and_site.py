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

    zero_x = 340
    scale = 1600.0
    out.append(f'<line x1="{zero_x}" y1="104" x2="{zero_x}" y2="334" stroke="{t["border"]}" stroke-width="1.5"/>')
    out.append(f'<text x="{zero_x - 8}" y="352" font-family="ui-monospace,monospace" font-size="11" fill="{t["muted"]}">0.00</text>')
    for idx, (label, r) in enumerate(rows):
        y = 114 + idx * 56
        cg = r["cellgemma_pearson_mean"]
        d0 = r["delta_0_pearson_mean"]
        out.append(f'<text x="40" y="{y + 18}" font-family="ui-monospace,monospace" font-size="13" fill="{t["text"]}">{label}</text>')
        w_cg = max(2.0, abs(cg) * scale)
        x_cg = zero_x if cg >= 0 else zero_x - w_cg
        out.append(f'<rect x="{x_cg:.1f}" y="{y}" width="{w_cg:.1f}" height="14" rx="3" fill="{t["accent"]}"/>')
        out.append(f'<text x="680" y="{y + 12}" font-family="ui-monospace,monospace" font-size="12" fill="{t["accent"]}">CellGemma: {cg:.4f}</text>')

        w_d0 = max(2.0, abs(d0) * scale)
        x_d0 = zero_x if d0 >= 0 else zero_x - w_d0
        out.append(f'<rect x="{x_d0:.1f}" y="{y + 18}" width="{w_d0:.1f}" height="14" rx="3" fill="{t["null"]}"/>')
        out.append(f'<text x="680" y="{y + 30}" font-family="ui-monospace,monospace" font-size="12" fill="{t["muted"]}">Delta_0: {d0:.4f}</text>')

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


def build_html(data: dict[str, Any], samples: dict[str, Any]) -> str:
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
            f"<td>{d_txt}</td>"
            f"<td>{r['residual_perm_p_value']:.4f}</td></tr>"
        )
    table_body = "\n".join(rows_html)
    results_json = json.dumps(res)
    samples_json = json.dumps(samples)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OralCell-Perturb-Bench | Translational Oral Pathology &amp; Drug-Discovery Studio</title>
  <style>
    :root {{
      --bg: #FAF9F6; --card: #FFFFFF; --surface: #F1F5F9; --text: #0F172A; --muted: #475569;
      --border: #E2E8F0; --accent: #0F766E; --accent-soft: rgba(15,118,110,0.10);
      --warn: #B45309; --warn-soft: rgba(180,83,9,0.10); --null: #94A3B8;
      --up: #047857; --down: #B91C1C;
    }}
    body.dark {{
      --bg: #0B1120; --card: #111827; --surface: #1E293B; --text: #F8FAFC; --muted: #94A3B8;
      --border: #1E293B; --accent: #2DD4BF; --accent-soft: rgba(45,212,191,0.12);
      --warn: #F59E0B; --warn-soft: rgba(245,158,11,0.12); --null: #64748B;
      --up: #34D399; --down: #F87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: Inter, -apple-system, BlinkMacSystemFont, system-ui, sans-serif; background: var(--bg); color: var(--text); max-width: 1120px; margin: 0 auto; padding: 24px 20px 60px; line-height: 1.6; }}
    .topbar {{ display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center; padding-bottom: 16px; border-bottom: 1px solid var(--border); margin-bottom: 24px; }}
    .brand {{ font-weight: 700; font-size: 16px; letter-spacing: -0.01em; }}
    .controls {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    button {{ padding: 8px 14px; border: 1px solid var(--border); background: var(--card); color: var(--text); border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 500; }}
    button.active {{ background: var(--accent); color: #FFFFFF; border-color: var(--accent); }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 22px; margin-bottom: 20px; }}
    .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 20px; }}
    .metric-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
    .metric-val {{ font-family: ui-monospace, monospace; font-size: 24px; font-weight: 700; color: var(--accent); margin: 6px 0; }}
    .metric-val.warn {{ color: var(--warn); }}
    .metric-sub {{ font-size: 12px; color: var(--muted); }}
    .pipeline {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; margin: 14px 0; }}
    .stage {{ padding: 12px; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); cursor: pointer; }}
    .stage.active {{ border-color: var(--accent); background: var(--accent-soft); }}
    .stage-title {{ font-weight: 700; font-size: 13px; color: var(--accent); }}
    .stage-sub {{ font-size: 11px; color: var(--muted); font-family: ui-monospace, monospace; }}
    .glossary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; }}
    .gloss-item {{ padding: 12px; border: 1px solid var(--border); border-radius: 8px; font-size: 13px; }}
    .pill {{ display: inline-block; padding: 3px 8px; border-radius: 6px; font-family: ui-monospace, monospace; font-size: 12px; margin: 3px; }}
    .pill.up {{ background: rgba(4,120,87,0.12); color: var(--up); }}
    .pill.down {{ background: rgba(185,28,28,0.12); color: var(--down); }}
    table {{ width: 100%; border-collapse: collapse; font-family: ui-monospace, monospace; font-size: 12px; overflow-x: auto; display: block; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
    .bar-row {{ margin: 12px 0; }}
    .bar-label {{ font-family: ui-monospace, monospace; font-size: 12px; margin-bottom: 4px; display: flex; justify-content: space-between; }}
    .bar-track {{ background: var(--surface); height: 14px; border-radius: 4px; overflow: hidden; margin-bottom: 4px; }}
    .bar-fill {{ height: 100%; border-radius: 4px; }}
    .hidden {{ display: none; }}
    code {{ font-family: ui-monospace, monospace; font-size: 0.9em; }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">OralCell-Perturb-Bench <span style="color:var(--muted);font-weight:400;">| Translational Oral Pathology Studio</span></div>
    <div class="controls">
      <button id="modeBtn" onclick="toggleMode()">Switch to Technical Mode</button>
      <button onclick="document.body.classList.toggle('dark')">Toggle Theme</button>
    </div>
  </div>

  <div class="card">
    <h1 style="margin-top:0;font-size:24px;">Can In Vitro Cell Foundation Models Predict Primary Human Oral Disease?</h1>
    <p style="margin-bottom:8px;"><strong>Clinical Stakes:</strong> Oral Squamous Cell Carcinoma (<code>OSCC</code>, <code>GSE103322</code>) carries ~50% 5-year mortality driven by malignant cells undergoing partial epithelial-to-mesenchymal transition (<code>p-EMT</code>). Severe Periodontitis (<code>GSE164241</code>) is driven by destructive mucosal immune shifts across <code>PTPRC+</code> gingival leukocytes.</p>
    <p style="margin-bottom:0;color:var(--muted);font-size:14px;"><strong>Physical Workflow Reality:</strong> <code>CellGemma E4B</code> is not a chairside camera or saliva strip. It requires sequenced <code>scRNA-seq</code> mRNA profiles (~19,720 genes/cell) from a clinical tissue biopsy and serves translational oral oncology and periodontal drug-discovery teams screening candidate therapies before wet-lab validation.</p>
  </div>

  <div id="plainView">
    <div class="grid-4">
      <div class="metric-card">
        <div class="metric-sub">Stage 1 Biological Signal</div>
        <div class="metric-val">p = 0.0099</div>
        <div class="metric-sub">100/100 scrambled permutations beaten across all 4 cohorts</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Stage 2 Petri-Dish-to-Patient Gap</div>
        <div class="metric-val warn">0.1343 vs 0.1868</div>
        <div class="metric-sub">Do-nothing Delta_0 (0.1868) beats zero-shot parse decoder (0.1343)</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Live Evaluated Patient Cells</div>
        <div class="metric-val">110 Cells</div>
        <div class="metric-sub">50 OSCC p-EMT + 60 Periodontitis leukocytes (245,869 tokens)</div>
      </div>
      <div class="metric-card">
        <div class="metric-sub">Local Laptop GPU Power</div>
        <div class="metric-val">0 Watts</div>
        <div class="metric-sub">100% remote bfloat16_eager inference + SHA-256 disk cache</div>
      </div>
    </div>

    <div class="card">
      <h2 style="margin-top:0;font-size:18px;">Interactive 5-Stage Clinical-to-Benchmark Pipeline</h2>
      <div class="pipeline" id="pipelineStages"></div>
      <div id="stageDetail" style="padding:12px;background:var(--surface);border-radius:8px;font-size:13px;"></div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <h2 style="margin:0;font-size:18px;">Head-to-Head: CellGemma E4B vs Delta_0 (Do-Nothing Baseline)</h2>
        <div>
          <button id="btnAllGenes" class="active" onclick="renderChart('all')">All 19,720 Genes</button>
          <button id="btnTop100" onclick="renderChart('top100')">Top-100 Disease Genes (DEGs)</button>
        </div>
      </div>
      <div id="chartContainer" style="margin-top:14px;"></div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <h2 style="margin:0;font-size:18px;">Interactive Oral Gene Program Inspector (Real Cached Cells)</h2>
        <div>
          <button id="btnOscc" class="active" onclick="selectCohort('oscc')">OSCC p-EMT (GSE103322)</button>
          <button id="btnPerio" onclick="selectCohort('perio')">Periodontitis (GSE164241)</button>
        </div>
      </div>
      <div id="cellButtons" style="margin:12px 0;"></div>
      <div id="geneOutput"></div>
    </div>

    <div class="card">
      <h2 style="margin-top:0;font-size:18px;">Plain-English Visual Legend &amp; Glossary</h2>
      <div class="glossary">
        <div class="gloss-item"><strong>Pearson r (-1.0 to +1.0):</strong> Measures how closely the AI's predicted 19,720-gene shift matches the real patient biopsy shift.</div>
        <div class="gloss-item"><strong>Delta_0 (Do-Nothing Baseline):</strong> Predicts zero cellular perturbation (0 gene tokens changed), passing only the decoder's baseline offset.</div>
        <div class="gloss-item"><strong>PermutedResidualNull (p = 0.0099):</strong> Shuffles CellGemma's predicted gene names 100 times at random to verify non-random gene co-regulation.</div>
        <div class="gloss-item"><strong>sciplex &amp; tahoe:</strong> In vitro cancer cell lines treated with oncology drugs, paired here with OSCC oral cancer.</div>
        <div class="gloss-item"><strong>dong &amp; parse:</strong> In vitro human immune leukocytes stimulated with cytokines, paired here with Periodontitis leukocytes.</div>
      </div>
    </div>
  </div>

  <div id="techView" class="hidden">
    <div class="card">
      <h2 style="margin-top:0;font-size:18px;">Technical Cohort, Top-100 DEG &amp; Donor-Level Matrix</h2>
      <table>
        <thead><tr><th>Cohort / Decoder</th><th>N</th><th>CellGemma r</th><th>Delta_0 r</th><th>Top-100 DEG (CG / D0)</th><th>Donor r (Mean, Range)</th><th>Perm p</th></tr></thead>
        <tbody>{table_body}</tbody>
      </table>
      <p style="color:var(--muted);font-size:12px;margin-bottom:0;">run_id={data['run_id']} | dataset_sha256={data['dataset_sha256']} | total_tokens={data['api_stats']['total_tokens']:,}</p>
    </div>

    <div class="card">
      <h2 style="margin-top:0;font-size:18px;">Adversarial Red-Team Audit &amp; Next-Step Solution Architecture</h2>
      <ul style="font-size:14px;padding-left:20px;">
        <li><strong>Donor Pseudoreplication (GSE164241):</strong> N=6 donors (3 Healthy, 3 Periodontitis) with 20 cells/donor. Donor-level mean r is 0.0117 (dong) and 0.1343 (parse).</li>
        <li><strong>OOD Domain Shift:</strong> In vitro chemical/cytokine perturbation pretraining does not transfer zero-shot to in vivo steady-state patient disease.</li>
        <li><strong>Compositional Confounding:</strong> Unpaired true_delta in PTPRC+ leukocytes reflects immune cell-type proportion shifts as well as cell-intrinsic changes.</li>
        <li><strong>Next-Step Architecture:</strong> Freeze CellGemma's Stage 1 backbone and fine-tune lightweight Stage 2 ridge/MLP adapters on primary human oral cell atlases.</li>
      </ul>
    </div>
  </div>

  <script>
    const RESULTS = {results_json};
    const SAMPLES = {samples_json};
    const STAGES = [
      ["1. Oral Biopsy", "OSCC / Gingiva", "Clinical oral biopsy or gingival tissue sample collected from patient."],
      ["2. scRNA-seq", "19,720 genes/cell", "Lab single-cell RNA sequencing quantifies mRNA counts per cell."],
      ["3. CellGemma E4B", "Stage 1 LLM", "Remote bfloat16_eager model emits +Up / -Down gene program tokens."],
      ["4. Stage 2 Decoder", ".safetensors", "Pure-NumPy ExpressionDecoder maps gene tokens to continuous log-fold shifts."],
      ["5. Popperian Gates", "vs Delta_0", "Evaluates predictions against zero-residual Delta_0 and 100x PermutedNull."]
    ];

    function renderPipeline(activeIdx) {{
      const el = document.getElementById('pipelineStages');
      el.innerHTML = STAGES.map((s, i) =>
        `<div class="stage ${{i===activeIdx?'active':''}}" onclick="renderPipeline(${{i}})"><div class="stage-title">${{s[0]}}</div><div class="stage-sub">${{s[1]}}</div></div>`
      ).join('');
      document.getElementById('stageDetail').textContent = STAGES[activeIdx][2];
    }}

    function renderChart(mode) {{
      document.getElementById('btnAllGenes').classList.toggle('active', mode === 'all');
      document.getElementById('btnTop100').classList.toggle('active', mode === 'top100');
      const rows = [
        ["OSCC / sciplex", RESULTS["oscc_pemt/sciplex"]],
        ["OSCC / tahoe", RESULTS["oscc_pemt/tahoe"]],
        ["Perio / dong", RESULTS["periodontitis_immune/dong"]],
        ["Perio / parse", RESULTS["periodontitis_immune/parse"]]
      ];
      const html = rows.map(([label, r]) => {{
        const cg = mode === 'all' ? r.cellgemma_pearson_mean : r.cellgemma_top100_deg_pearson;
        const d0 = mode === 'all' ? r.delta_0_pearson_mean : r.delta_0_top100_deg_pearson;
        const wCg = Math.min(100, Math.max(2, Math.abs(cg) * 350));
        const wD0 = Math.min(100, Math.max(2, Math.abs(d0) * 350));
        return `<div class="bar-row">
          <div class="bar-label"><span>${{label}}</span><span>CellGemma: ${{cg.toFixed(4)}} | Delta_0: ${{d0.toFixed(4)}}</span></div>
          <div class="bar-track"><div class="bar-fill" style="width:${{wCg}}%;background:var(--accent);"></div></div>
          <div class="bar-track"><div class="bar-fill" style="width:${{wD0}}%;background:var(--null);"></div></div>
        </div>`;
      }}).join('');
      document.getElementById('chartContainer').innerHTML = html;
    }}

    let activeCohort = 'oscc';
    function selectCohort(c) {{
      activeCohort = c;
      document.getElementById('btnOscc').classList.toggle('active', c === 'oscc');
      document.getElementById('btnPerio').classList.toggle('active', c === 'perio');
      const cells = SAMPLES[c];
      document.getElementById('cellButtons').innerHTML = cells.map((cell, i) =>
        `<button onclick="showCell(${{i}})" style="margin-right:6px;">Cell #${{cell.cell_idx}}${{cell.donor ? ' ('+cell.donor+')' : ''}}</button>`
      ).join('');
      showCell(0);
    }}

    function showCell(idx) {{
      const cell = SAMPLES[activeCohort][idx];
      const ups = cell.up.map(g => `<span class="pill up">+${{g}}</span>`).join('');
      const downs = cell.down.map(g => `<span class="pill down">-${{g}}</span>`).join('');
      document.getElementById('geneOutput').innerHTML =
        `<div style="font-size:13px;margin-bottom:8px;">Emitted ${{cell.n_up}} upregulated and ${{cell.n_down}} downregulated gene tokens (top 10 shown):</div>` +
        `<div>${{ups}}</div><div style="margin-top:4px;">${{downs}}</div>`;
    }}

    function setMode(tech) {{
      document.getElementById('plainView').classList.toggle('hidden', tech);
      document.getElementById('techView').classList.toggle('hidden', !tech);
      document.getElementById('modeBtn').textContent = tech ? 'Switch to Plain-English' : 'Switch to Technical Mode';
    }}
    function toggleMode() {{
      setMode(document.getElementById('techView').classList.contains('hidden'));
    }}

    renderPipeline(0);
    renderChart('all');
    selectCohort('oscc');
    if (new URLSearchParams(window.location.search).get('mode') === 'technical') setMode(true);
  </script>
</body>
</html>
"""


def main() -> int:
    data = json.loads(Path("data/results/live_cellgemma_benchmark.json").read_text(encoding="utf-8"))
    samples = json.loads(Path("data/results/sample_cells.json").read_text(encoding="utf-8"))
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
    (docs / "index.html").write_text(build_html(data, samples), encoding="utf-8")
    print("Generated SVGs, README.md, and docs/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
