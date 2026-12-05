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
    tot_tok = f"{data['api_stats']['total_tokens']:,}"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OralCell-Perturb-Bench | Interactive Cellular Perturbation Studio</title>
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%230F766E' stroke-width='2'%3E%3Ccircle cx='12' cy='12' r='9'/%3E%3Ccircle cx='12' cy='12' r='3'/%3E%3C/svg%3E">
  <style>
    :root {{
      --bg: #F7F8FA; --card: #FFFFFF; --surface: #F1F4F8; --text: #0F172A; --muted: #475569;
      --border: rgba(15,23,42,0.10); --border-strong: rgba(15,23,42,0.18);
      --accent: #0F766E; --accent-soft: rgba(15,118,110,0.10); --accent-fg: #FFFFFF;
      --warn: #B45309; --warn-soft: rgba(180,83,9,0.10); --null: #64748B;
      --up: #047857; --down: #B91C1C; --glass: rgba(255,255,255,0.86);
      --stage-bg: #0B1220; --stage-grid: rgba(148,163,184,0.10);
    }}
    body.dark {{
      --bg: #070B12; --card: #0F172A; --surface: #172133; --text: #F8FAFC; --muted: #94A3B8;
      --border: rgba(255,255,255,0.10); --border-strong: rgba(255,255,255,0.20);
      --accent: #14B8A6; --accent-soft: rgba(20,184,166,0.14); --accent-fg: #042F2E;
      --warn: #F59E0B; --warn-soft: rgba(245,158,11,0.14); --null: #94A3B8;
      --up: #34D399; --down: #F87171; --glass: rgba(15,23,42,0.84);
      --stage-bg: #050811; --stage-grid: rgba(148,163,184,0.08);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ max-width: 100%; overflow-x: hidden; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'IBM Plex Sans', 'Inter', system-ui, sans-serif;
      background: var(--bg); color: var(--text); margin: 0; padding: 0 0 64px; line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }}
    .topbar {{
      position: sticky; top: 0; z-index: 40; height: 54px; padding: 0 24px;
      background: var(--glass); backdrop-filter: blur(18px) saturate(160%); -webkit-backdrop-filter: blur(18px);
      border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .brand {{ display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; letter-spacing: -0.02em; min-width: 0; }}
    .brand-mark {{
      width: 26px; height: 26px; border-radius: 7px; background: var(--accent-soft);
      border: 1px solid var(--accent); color: var(--accent); display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    }}
    .brand-sub {{ color: var(--muted); font-weight: 400; font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .controls {{ display: flex; gap: 8px; flex-wrap: nowrap; flex-shrink: 0; }}
    button {{
      padding: 6px 12px; border: 1px solid var(--border-strong); background: var(--card); color: var(--text);
      border-radius: 7px; cursor: pointer; font-size: 12px; font-weight: 600; white-space: nowrap;
      transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    }}
    button.active {{ background: var(--accent); color: var(--accent-fg); border-color: var(--accent); }}
    .wrap {{ max-width: 1360px; margin: 0 auto; padding: 18px 20px 0; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; margin-bottom: 16px; }}
    .hero-grid {{ display: grid; grid-template-columns: 1.55fr 1fr; gap: 16px; margin-bottom: 16px; align-items: stretch; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }}
    .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; justify-content: space-between; }}
    .kpi-label {{ font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
    .kpi-val {{ font-family: ui-monospace, 'JetBrains Mono', monospace; font-size: 20px; font-weight: 700; color: var(--accent); margin: 4px 0 2px; font-variant-numeric: tabular-nums; }}
    .kpi-val.warn {{ color: var(--warn); }}
    .kpi-sub {{ font-size: 11.5px; color: var(--muted); line-height: 1.35; }}
    .pipeline-strip {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-top: 12px; }}
    .pipe-step {{ background: var(--surface); border: 1px solid var(--border); border-radius: 9px; padding: 10px 12px; display: flex; align-items: center; gap: 10px; }}
    .pipe-icon {{ width: 32px; height: 32px; border-radius: 8px; background: var(--accent-soft); color: var(--accent); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
    .pipe-title {{ font-size: 12px; font-weight: 700; color: var(--text); }}
    .pipe-sub {{ font-size: 11px; font-family: ui-monospace, monospace; color: var(--muted); }}
    .legend-bar {{
      display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--muted);
      padding: 9px 14px; background: var(--surface); border-radius: 9px; margin-bottom: 16px; border: 1px solid var(--border);
    }}
    .workbench {{ display: grid; grid-template-columns: 310px minmax(0, 1fr); gap: 16px; align-items: start; }}
    .left-rail {{ position: sticky; top: 70px; }}
    .rail-group {{ margin-bottom: 14px; }}
    .rail-label {{ font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 6px; }}
    .telemetry-box {{ background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px; font-size: 12px; }}
    .tel-row {{ display: flex; justify-content: space-between; padding: 3px 0; border-bottom: 1px solid var(--border); font-family: ui-monospace, monospace; font-size: 11.5px; }}
    .tel-row:last-child {{ border-bottom: none; }}
    .dark-stage {{
      background: var(--stage-bg); border: 1px solid rgba(148,163,184,0.18); border-radius: 10px; padding: 12px; color: #E2E8F0;
    }}
    .pill {{ display: inline-block; padding: 3px 8px; border-radius: 5px; font-family: ui-monospace, monospace; font-size: 11px; margin: 2px; border: 1px solid transparent; }}
    .pill.up {{ background: rgba(16,185,129,0.14); color: var(--up); border-color: rgba(16,185,129,0.28); }}
    .pill.down {{ background: rgba(244,63,94,0.14); color: var(--down); border-color: rgba(244,63,94,0.28); }}
    .pill.selected {{ box-shadow: 0 0 0 2px var(--warn); }}
    table {{ width: 100%; border-collapse: collapse; font-family: ui-monospace, monospace; font-size: 12px; overflow-x: auto; display: block; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
    .hidden {{ display: none; }}
    code {{ font-family: ui-monospace, monospace; font-size: 0.9em; }}
    select {{ width: 100%; padding: 8px; border-radius: 7px; border: 1px solid var(--border-strong); background: var(--surface); color: var(--text); font-family: ui-monospace, monospace; font-size: 12px; }}
    svg.full-svg {{ width: 100%; height: auto; display: block; }}
    @media (max-width: 1020px) {{
      .hero-grid {{ grid-template-columns: 1fr; }}
      .pipeline-strip {{ grid-template-columns: repeat(2, 1fr); }}
      .workbench {{ grid-template-columns: 1fr; }}
      .left-rail {{ position: static; }}
    }}
    @media (max-width: 760px) {{
      .topbar {{ height: auto; padding: 10px 14px; flex-wrap: wrap; }}
      .controls {{ flex-wrap: wrap; width: 100%; }}
      .brand-sub {{ display: none; }}
      .pipeline-strip {{ grid-template-columns: 1fr; }}
      .kpi-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-mark">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/></svg>
      </div>
      <span>OralCell-Perturb-Bench</span>
      <span class="brand-sub">| Interactive Cellular Perturbation &amp; Oral Biopsy Studio</span>
    </div>
    <div class="controls">
      <button id="btnStudioTab" class="active" onclick="setMode(false)">Interactive Biopsy Studio</button>
      <button id="btnAuditTab" onclick="setMode(true)">Statistical &amp; Red-Team Audit</button>
      <button onclick="document.body.classList.toggle('dark')">Toggle Theme</button>
    </div>
  </div>

  <div class="wrap">
    <div class="hero-grid">
      <div class="card" style="margin-bottom:0;display:flex;flex-direction:column;justify-content:space-between;">
        <div>
          <h1 style="margin:0 0 8px;font-size:21px;letter-spacing:-0.02em;">From Oral Biopsy to Virtual Cell: Testing Google CellGemma E4B on Human Mouth Disease</h1>
          <p style="margin:0 0 6px;font-size:13.5px;"><strong>Clinical Stakes:</strong> Oral Squamous Cell Carcinoma (<code>OSCC</code>, <code>GSE103322</code>) carries ~50% 5-year mortality driven by malignant <code>p-EMT</code> invasion. Severe Periodontitis (<code>GSE164241</code>) drives alveolar bone loss via <code>PTPRC+</code> gingival leukocytes.</p>
          <p style="margin:0;font-size:13px;color:var(--muted);"><strong>Physical Requirement &amp; Finding:</strong> <code>CellGemma E4B</code> requires sequenced <code>scRNA-seq</code> mRNA counts (~19,720 genes/cell) from a biopsy. Stage 1 captures real gene co-regulation (<code>p = 0.0099</code>), yet zero-shot Stage 2 fails to beat the do-nothing <code>Delta_0</code> baseline (<code>0.1343</code> vs <code>0.1868</code> on <code>parse</code>).</p>
        </div>
        <div class="pipeline-strip">
          <div class="pipe-step">
            <div class="pipe-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2C7 2 4 6 4 10c0 5 3 11 5 11 1.5 0 1.5-4 3-4s1.5 4 3 4c2 0 5-6 5-11 0-4-3-8-8-8z"/></svg></div>
            <div><div class="pipe-title">1. Oral Biopsy</div><div class="pipe-sub">OSCC / Gingiva</div></div>
          </div>
          <div class="pipe-step">
            <div class="pipe-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 18h16M7 14v-4M12 14V6M17 14v-7"/></svg></div>
            <div><div class="pipe-title">2. scRNA-seq</div><div class="pipe-sub">19,720 mRNAs</div></div>
          </div>
          <div class="pipe-step">
            <div class="pipe-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="M9 9h6v6H9z"/></svg></div>
            <div><div class="pipe-title">3. CellGemma</div><div class="pipe-sub">Stage 1 E4B</div></div>
          </div>
          <div class="pipe-step">
            <div class="pipe-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="12" r="2"/><circle cx="18" cy="7" r="2"/><circle cx="18" cy="17" r="2"/><path d="M8 12l8-4M8 12l8 4"/></svg></div>
            <div><div class="pipe-title">4. Stage 2 MLP</div><div class="pipe-sub">.safetensors</div></div>
          </div>
          <div class="pipe-step">
            <div class="pipe-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h18M12 3v18"/></svg></div>
            <div><div class="pipe-title">5. Delta_0 Gate</div><div class="pipe-sub">Popperian Null</div></div>
          </div>
        </div>
      </div>

      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">Stage 1 Signal</div>
          <div class="kpi-val">p = 0.0099</div>
          <div class="kpi-sub">100/100 scrambled nulls beaten across all 4 cohorts</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Delta_0 OOD Gap</div>
          <div class="kpi-val warn">0.1343 vs 0.1868</div>
          <div class="kpi-sub">Zero-change Delta_0 beats zero-shot parse decoder</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Patient Biopsy Cells</div>
          <div class="kpi-val">110 Cells</div>
          <div class="kpi-sub">{tot_tok} live tokens (50 OSCC + 60 Perio, 0W local GPU)</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Stage 2 Compression</div>
          <div class="kpi-val warn">15-20x</div>
          <div class="kpi-sub">Petri-dish decoders compress +-6.0 biopsy shifts to +-0.3</div>
        </div>
      </div>
    </div>

    <div class="legend-bar">
      <span><strong>Pearson r:</strong> -1 to +1 linear match</span>
      <span><strong>Delta_0:</strong> 0-gene-token baseline</span>
      <span><strong>Perm p = 0.0099:</strong> 100x gene-shuffle null</span>
      <span><strong>sciplex / tahoe:</strong> in vitro cancer drug screens</span>
      <span><strong>dong / parse:</strong> in vitro immune cytokine screens</span>
    </div>

    <div id="plainView">
      <div class="workbench">
        <div class="card left-rail" style="margin-bottom:0;">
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
            <div class="rail-label">3. Gene Scope (Canvas A)</div>
            <button id="btnAllGenes" class="active" onclick="setScope('all')">All 19,720</button>
            <button id="btnTop100" onclick="setScope('top100')">Top-100 DEGs</button>
          </div>
          <div class="rail-group">
            <div class="rail-label">4. Patient Cell (110 Cached)</div>
            <select id="cellSelect" onchange="selectCell(Number(this.value))"></select>
          </div>
          <div class="rail-group" style="margin-bottom:0;">
            <div class="rail-label">Live Cohort &amp; Cell Telemetry</div>
            <div id="telemetryBox" class="telemetry-box"></div>
          </div>
        </div>

        <div style="min-width:0;">
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
              <h2 style="margin:0;font-size:16px;">Virtual Oral Cell Perturbation Stage (Selected Patient Cell Biology)</h2>
              <span id="cellMapBadge" style="font-family:ui-monospace,monospace;font-size:11.5px;color:var(--accent);"></span>
            </div>
            <div class="dark-stage">
              <div id="cellMapSvg"></div>
            </div>
            <div id="cellMapReadout" style="margin-top:10px;padding:10px 12px;background:var(--surface);border-radius:8px;font-size:12.5px;color:var(--muted);">Click any gene node in the cellular compartments or pill below to inspect its oral pathology and OpenTargets context.</div>
          </div>

          <div class="card">
            <h2 style="margin:0 0 8px;font-size:16px;">Canvas A: Signed Diverging Benchmark &amp; 110-Cell Distribution (-0.35 to +0.35)</h2>
            <div id="canvasA"></div>
          </div>

          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
              <h2 style="margin:0;font-size:16px;">Canvas B: Top-100 True DEGs (True Biopsy vs Stage 2 Decoded Log-Delta)</h2>
              <div>
                <button id="btnShowCG" class="active" onclick="setScatterSeries('cg')">CellGemma E4B</button>
                <button id="btnShowD0" onclick="setScatterSeries('d0')">Overlay Delta_0</button>
              </div>
            </div>
            <div id="canvasB"></div>
            <div id="scatterTip" style="margin-top:8px;padding:8px 10px;background:var(--surface);border-radius:6px;font-size:12px;font-family:ui-monospace,monospace;color:var(--muted);">Hover or click any gene dot above to inspect True Biopsy vs CellGemma vs Delta_0.</div>
          </div>

          <div class="card" style="margin-bottom:0;">
            <h2 style="margin:0 0 8px;font-size:16px;">Canvas C: Selected Cell Stage 1 Gene Program &amp; Pathology Mechanisms</h2>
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
        <p style="color:var(--muted);font-size:12px;margin-bottom:0;">run_id={data['run_id']} | dataset_sha256={data['dataset_sha256']} | total_tokens={tot_tok}</p>
      </div>

      <div class="card">
        <h2 style="margin-top:0;font-size:17px;">GSE164241 Per-Donor Dispersion (GSM5005048, GSM5005049, GSM5005051)</h2>
        <p style="font-size:13px;color:var(--muted);margin-top:0;">Exact 20-cell mean Pearson r per healthy-to-periodontitis donor vs Delta_0 baseline.</p>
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

      <div class="card" style="margin-bottom:0;">
        <h2 style="margin-top:0;font-size:17px;">Adversarial Red-Team Audit &amp; Oral-Atlas Stage 2 Calibration Blueprint</h2>
        <ul style="font-size:13.5px;padding-left:20px;margin-bottom:0;">
          <li><strong>Donor Pseudoreplication (GSE164241):</strong> N=6 donors (3 Healthy, 3 Periodontitis), 20 cells/donor. Donor-level means span 0.1070 to 0.1559 (parse) and -0.0094 to 0.0240 (dong).</li>
          <li><strong>Petri-Dish Amplitude Compression:</strong> Stage 2 linear decoders trained on in vitro cell lines compress primary tissue shifts by ~15-20x (+-0.3 vs +-6.0 log-units).</li>
          <li><strong>Compositional Confounding:</strong> Unpaired true_delta in PTPRC+ leukocytes mixes cell-type frequency shifts with cell-intrinsic programs.</li>
          <li><strong>Stage 2 Ridge Calibration Blueprint:</strong> Freeze Stage 1 CellGemma token embeddings z_i and fit a donor-cross-validated ridge map delta_hat = W z_i + b_oral directly on paired primary oral mucosal atlases.</li>
        </ul>
      </div>
    </div>
  </div>

  <script>
    const RESULTS = {results_json};
    const PAYLOAD = {payload_json};
    const GENE_ROLES = {{
      "MMP1": {{ comp: "ecm", role: "Matrix metalloproteinase-1: degrades interstitial collagen and bone matrix during OSCC invasion.", ot: "HNSCC / OSCC (EFO_0000181) | Small molecule / TIMP axis" }},
      "CDH1": {{ comp: "junction", role: "E-cadherin loss (-CDH1): canonical hallmark of epithelial-to-mesenchymal transition (p-EMT).", ot: "HNSCC / OSCC | Biomarker / adhesion pathway" }},
      "EPCAM": {{ comp: "junction", role: "Epithelial cell adhesion molecule loss (-EPCAM): reflects loss of epithelial polarity.", ot: "OSCC epithelial surface marker" }},
      "DSP": {{ comp: "junction", role: "Desmoplakin loss (-DSP): desmosomal junction disassembly during tumor detachment.", ot: "Epithelial junction integrity marker" }},
      "KRT19": {{ comp: "junction", role: "Keratin 19: classic epithelial differentiation marker lost in p-EMT.", ot: "OSCC epithelial cytokeratin" }},
      "KRT17": {{ comp: "junction", role: "Keratin 17: stratified epithelial cytoskeleton shift in OSCC.", ot: "OSCC squamous stress keratin" }},
      "KRT14": {{ comp: "junction", role: "Keratin 14: basal stratified squamous epithelial marker.", ot: "Basal epithelial identity marker" }},
      "KRT5": {{ comp: "junction", role: "Keratin 5: basal epithelial cytokeratin paired with KRT14.", ot: "Basal epithelial identity marker" }},
      "S100A2": {{ comp: "junction", role: "S100 calcium-binding protein A2: squamous epithelial stress and p-EMT marker.", ot: "OSCC p-EMT landmark" }},
      "S100A8": {{ comp: "cytokine", role: "Calprotectin subunit A8: mucosal alarmin in oral inflammation and OSCC.", ot: "OSCC & Periodontitis | TLR4-RAGE axis" }},
      "S100A9": {{ comp: "cytokine", role: "Calprotectin subunit A9: dimerizes with S100A8 in oral inflammation.", ot: "OSCC & Periodontitis | TLR4-RAGE axis" }},
      "SERPINE2": {{ comp: "ecm", role: "Serpin peptidase inhibitor E2: promotes ECM remodeling and p-EMT invasion.", ot: "OSCC extracellular matrix protease" }},
      "SERPINB5": {{ comp: "ecm", role: "Maspin (SERPINB5): squamous epithelial protease inhibitor.", ot: "OSCC invasion regulator" }},
      "SULF1": {{ comp: "ecm", role: "Sulfatase 1: modulates heparan sulfate proteoglycans at the invasive OSCC front.", ot: "Extracellular matrix remodeling" }},
      "SNAI2": {{ comp: "nucleus", role: "Slug (SNAI2): master EMT transcription factor repressing E-cadherin.", ot: "OSCC nuclear p-EMT driver" }},
      "VIM": {{ comp: "junction", role: "Vimentin: mesenchymal intermediate filament upregulated during p-EMT.", ot: "Canonical EMT structural marker" }},
      "PLAU": {{ comp: "ecm", role: "Urokinase plasminogen activator: drives pericellular proteolysis at tumor front.", ot: "ECM invasion protease" }},
      "SLPI": {{ comp: "cytokine", role: "Secretory leukocyte protease inhibitor: mucosal barrier defense protein.", ot: "Oral mucosal defense" }},
      "TLR4": {{ comp: "nucleus", role: "Toll-like receptor 4: innate bacterial LPS sensor in gingival leukocytes.", ot: "Periodontitis innate immunity" }},
      "IL1B": {{ comp: "cytokine", role: "Interleukin-1 beta: pro-inflammatory cytokine driving alveolar bone resorption.", ot: "Periodontitis osteoclast activator" }},
      "PTGS2": {{ comp: "nucleus", role: "COX-2 (PTGS2): prostaglandin synthesis in acute periodontal inflammation.", ot: "Small-molecule COX-2 axis" }},
      "HLA-A": {{ comp: "nucleus", role: "MHC Class I heavy chain A: antigen presentation in inflamed gingival leukocytes.", ot: "Periodontitis immune synapse" }},
      "HLA-B": {{ comp: "nucleus", role: "MHC Class I heavy chain B: cytotoxic T-cell immune synapse activation.", ot: "Periodontitis (EFO_0000649) | Immune-checkpoint / TCR" }},
      "HLA-C": {{ comp: "nucleus", role: "MHC Class I heavy chain C: NK/T-cell recognition in periodontal lesions.", ot: "Periodontitis MHC-I" }},
      "HLA-E": {{ comp: "nucleus", role: "Non-classical MHC-I: regulates NK-cell and CD8+ T-cell checkpoint signaling.", ot: "Periodontitis checkpoint" }},
      "HLA-DRA": {{ comp: "nucleus", role: "MHC Class II alpha chain: professional antigen presentation in gingival APCs.", ot: "Periodontitis MHC-II landmark" }},
      "CD74": {{ comp: "nucleus", role: "MHC Class II invariant chain: coordinates antigen loading in macrophages/B-cells.", ot: "Periodontitis APC landmark" }},
      "B2M": {{ comp: "nucleus", role: "Beta-2 microglobulin: light chain stabilizing MHC-I surface expression.", ot: "Antigen presentation complex" }},
      "CXCL13": {{ comp: "cytokine", role: "B-cell chemoattractant: recruits B-cells/plasma cells in severe periodontitis.", ot: "Periodontitis (EFO_0000649) | CXCR5 axis" }},
      "CCL4": {{ comp: "cytokine", role: "MIP-1 beta: recruits monocytes and T-cells to gingiva.", ot: "Chemokine receptor CCR5 axis" }},
      "MZB1": {{ comp: "cytokine", role: "Marginal zone B1 protein: plasma-cell differentiation marker in periodontitis.", ot: "Advanced periodontal plasma cell" }},
      "IGKC": {{ comp: "cytokine", role: "Immunoglobulin kappa constant: local gingival plasma-cell antibody production.", ot: "Periodontal B-cell response" }},
      "NFKBIA": {{ comp: "nucleus", role: "NF-kappa-B inhibitor alpha: feedback regulator of acute inflammatory signaling.", ot: "Periodontitis (EFO_0000649) | Pathway modulator" }},
      "NLRP3": {{ comp: "nucleus", role: "NLRP3 inflammasome: drives caspase-1 and IL-1beta alveolar bone loss.", ot: "Periodontitis (EFO_0000649) | Small-molecule inhibitors" }},
      "ISG15": {{ comp: "nucleus", role: "Interferon-stimulated gene 15: innate interferon response in leukocytes.", ot: "Innate interferon module" }},
      "IFITM1": {{ comp: "nucleus", role: "Interferon-induced transmembrane protein 1: innate immune activation.", ot: "Innate interferon module" }},
      "IFITM2": {{ comp: "nucleus", role: "Interferon-induced transmembrane protein 2: innate immune activation.", ot: "Innate interferon module" }},
      "IFITM3": {{ comp: "nucleus", role: "Interferon-induced transmembrane protein 3: innate immune activation.", ot: "Innate interferon module" }},
      "IRF7": {{ comp: "nucleus", role: "Interferon regulatory factor 7: master regulator of type-I interferon.", ot: "Interferon transcription factor" }},
      "FCER1G": {{ comp: "cytokine", role: "Fc epsilon receptor Ig: myeloid/NK signaling in gingival inflammation.", ot: "Periodontitis leukocyte marker" }},
      "SOD2": {{ comp: "nucleus", role: "Mitochondrial superoxide dismutase 2: oxidative stress defense in inflamed gingiva.", ot: "Periodontitis oxidative stress" }}
    }};

    const DONOR_COLORS = {{ "GSM5005048": "#14B8A6", "GSM5005049": "#38BDF8", "GSM5005051": "#F59E0B" }};
    let state = {{ cohort: 'oscc', dec: 'sciplex', scope: 'all', cellIdx: 0, scatterOverlay: false, selectedGene: null }};

    function setCohort(c) {{
      state.cohort = c;
      state.dec = c === 'oscc' ? 'sciplex' : 'parse';
      state.cellIdx = c === 'oscc' ? 49 : 0;
      state.selectedGene = null;
      document.getElementById('btnOscc').classList.toggle('active', c === 'oscc');
      document.getElementById('btnPerio').classList.toggle('active', c === 'perio');
      renderDecoderButtons();
      populateCellSelect();
      document.getElementById('cellSelect').value = String(state.cellIdx);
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
      renderTelemetry();
    }}

    function setScatterSeries(mode) {{
      state.scatterOverlay = (mode === 'd0');
      document.getElementById('btnShowCG').classList.toggle('active', !state.scatterOverlay);
      document.getElementById('btnShowD0').classList.toggle('active', state.scatterOverlay);
      renderCanvasB();
    }}

    function selectCell(idx) {{
      state.cellIdx = idx;
      state.selectedGene = null;
      document.getElementById('cellSelect').value = String(idx);
      renderTelemetry();
      renderCellMap();
      renderCanvasA();
      renderCanvasC();
    }}

    function selectGene(g) {{
      state.selectedGene = g;
      const info = GENE_ROLES[g];
      if (info) {{
        document.getElementById('cellMapReadout').innerHTML = `<strong>${{g}}:</strong> ${{info.role}} <span style="color:var(--accent);font-family:ui-monospace,monospace;">[${{info.ot}}]</span>`;
      }} else {{
        document.getElementById('cellMapReadout').innerHTML = `<strong>${{g}}:</strong> Emitted in Stage 1 residual program for Cell #${{state.cellIdx}}.`;
      }}
      renderCellMap();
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

    function renderTelemetry() {{
      const key = (state.cohort === 'oscc' ? 'oscc_pemt/' : 'periodontitis_immune/') + state.dec;
      const r = RESULTS[key];
      const c = PAYLOAD.cells[state.cohort][state.cellIdx];
      const cr = c.r_by_dec[state.dec];
      const box = document.getElementById('telemetryBox');
      box.innerHTML =
        `<div class="tel-row"><span>Cohort/Dec</span><span>${{state.cohort}} / ${{state.dec}}</span></div>` +
        `<div class="tel-row"><span>Mean CG r</span><span>${{r.cellgemma_pearson_mean.toFixed(4)}}</span></div>` +
        `<div class="tel-row"><span>Mean Delta_0</span><span>${{r.delta_0_pearson_mean.toFixed(4)}}</span></div>` +
        `<div class="tel-row"><span>Top-100 DEG</span><span>${{r.cellgemma_top100_deg_pearson.toFixed(4)}} / ${{r.delta_0_top100_deg_pearson.toFixed(4)}}</span></div>` +
        `<div class="tel-row"><span>Cell #${{c.idx}} r</span><span>${{cr.cg.toFixed(4)}} (D0: ${{cr.d0.toFixed(4)}})</span></div>` +
        `<div class="tel-row"><span>Gene Tokens</span><span>+${{c.n_up}} / -${{c.n_down}}</span></div>` +
        (c.donor ? `<div class="tel-row"><span>GEO Donor</span><span>${{c.donor}}</span></div>` : '');
    }}

    function renderCellMap() {{
      const c = PAYLOAD.cells[state.cohort][state.cellIdx];
      document.getElementById('cellMapBadge').textContent = `Cell #${{c.idx}}${{c.donor?' | '+c.donor:''}} | +${{c.n_up}} / -${{c.n_down}} tokens`;
      const buckets = {{ ecm: [], junction: [], cytokine: [], nucleus: [] }};
      const addTok = (g, dir) => {{
        const info = GENE_ROLES[g];
        const comp = info ? info.comp : (dir === '+' ? 'cytokine' : 'nucleus');
        if (buckets[comp].length < 6) buckets[comp].push({{ g, dir, ann: Boolean(info) }});
      }};
      c.up.forEach(g => addTok(g, '+'));
      c.down.forEach(g => addTok(g, '-'));

      const zones = {{
        ecm:      {{ title: "EXTRACELLULAR / MATRIX INVASION", x: 18, y: 18, w: 260, h: 120, bx: 28, by: 46 }},
        junction: {{ title: "MEMBRANE & CELL JUNCTIONS",      x: 300, y: 18, w: 300, h: 120, bx: 310, by: 46 }},
        cytokine: {{ title: "SECRETED CHEMOKINES & ALARMINS", x: 622, y: 18, w: 280, h: 120, bx: 632, by: 46 }},
        nucleus:  {{ title: "ANTIGEN PRESENTATION & NUCLEUS",  x: 180, y: 158, w: 560, h: 112, bx: 194, by: 186 }}
      }};

      let svg = `<svg class="full-svg" viewBox="0 0 920 288" role="img" aria-label="Virtual Oral Cell Perturbation Stage">`;
      svg += `<defs><pattern id="cgrid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M 24 0 L 0 0 0 24" fill="none" stroke="rgba(148,163,184,0.09)" stroke-width="0.8"/></pattern></defs>`;
      svg += `<rect width="920" height="288" rx="8" fill="#0B1220"/><rect width="920" height="288" rx="8" fill="url(#cgrid)"/>`;
      svg += `<ellipse cx="460" cy="186" rx="340" ry="90" fill="rgba(20,184,166,0.05)" stroke="rgba(20,184,166,0.28)" stroke-dasharray="5 4"/>`;
      svg += `<ellipse cx="460" cy="212" rx="260" ry="58" fill="rgba(56,189,248,0.06)" stroke="rgba(56,189,248,0.32)"/>`;

      Object.entries(zones).forEach(([k, z]) => {{
        svg += `<rect x="${{z.x}}" y="${{z.y}}" width="${{z.w}}" height="${{z.h}}" rx="8" fill="rgba(15,23,42,0.72)" stroke="rgba(148,163,184,0.22)"/>`;
        svg += `<text x="${{z.x + 12}}" y="${{z.y + 18}}" font-family="ui-monospace,monospace" font-size="10" font-weight="700" fill="#94A3B8">${{z.title}}</text>`;
        const items = buckets[k];
        const cols = k === 'nucleus' ? 3 : 2;
        items.forEach((it, idx) => {{
          const col = idx % cols;
          const row = Math.floor(idx / cols);
          const nx = z.bx + col * (k === 'nucleus' ? 176 : 122);
          const ny = z.by + row * 28;
          const isUp = it.dir === '+';
          const fill = isUp ? 'rgba(16,185,129,0.18)' : 'rgba(244,63,94,0.18)';
          const stroke = state.selectedGene === it.g ? '#F59E0B' : (isUp ? '#10B981' : '#F43F5E');
          const txtCol = isUp ? '#34D399' : '#FB7185';
          svg += `<g style="cursor:pointer;" onclick="selectGene('${{it.g}}')">`;
          svg += `<rect x="${{nx}}" y="${{ny}}" width="${{k==='nucleus'?162:112}}" height="22" rx="5" fill="${{fill}}" stroke="${{stroke}}" stroke-width="${{state.selectedGene===it.g?2:1}}"/>`;
          svg += `<text x="${{nx + 8}}" y="${{ny + 15}}" font-family="ui-monospace,monospace" font-size="11" font-weight="600" fill="${{txtCol}}">${{it.dir}}${{it.g}}${{it.ann?' *':''}}</text>`;
          svg += `</g>`;
        }});
      }});
      svg += `</svg>`;
      document.getElementById('cellMapSvg').innerHTML = svg;
    }}

    function renderCanvasA() {{
      const key = (state.cohort === 'oscc' ? 'oscc_pemt/' : 'periodontitis_immune/') + state.dec;
      const r = RESULTS[key];
      const cells = PAYLOAD.cells[state.cohort];
      const zeroX = 430;
      const scale = 900; // 0.35 -> 315px
      const cg = state.scope === 'all' ? r.cellgemma_pearson_mean : r.cellgemma_top100_deg_pearson;
      const d0 = state.scope === 'all' ? r.delta_0_pearson_mean : r.delta_0_top100_deg_pearson;

      let svg = `<svg class="full-svg" viewBox="0 0 920 190" role="img" aria-label="Signed diverging benchmark and 110-cell strip">`;
      svg += `<rect x="14" y="8" width="12" height="10" rx="2" fill="var(--accent)"/><text x="32" y="17" font-size="11" fill="var(--text)">CellGemma E4B</text>`;
      svg += `<rect x="148" y="8" width="12" height="10" rx="2" fill="var(--null)"/><text x="166" y="17" font-size="11" fill="var(--muted)">Delta_0 Baseline</text>`;
      if (state.cohort === 'perio') {{
        let lx = 310;
        Object.entries(DONOR_COLORS).forEach(([dn, col]) => {{
          svg += `<circle cx="${{lx}}" cy="13" r="4" fill="${{col}}"/><text x="${{lx + 8}}" y="17" font-family="ui-monospace,monospace" font-size="10" fill="var(--muted)">${{dn}}</text>`;
          lx += 110;
        }});
      }}
      svg += `<line x1="${{zeroX}}" y1="30" x2="${{zeroX}}" y2="152" stroke="var(--border-strong)" stroke-width="1.5" stroke-dasharray="4 3"/>`;
      [-0.30, -0.15, 0.00, 0.15, 0.30].forEach(t => {{
        const tx = zeroX + t * scale;
        svg += `<line x1="${{tx}}" y1="152" x2="${{tx}}" y2="158" stroke="var(--muted)" stroke-width="1"/>`;
        svg += `<text x="${{tx}}" y="174" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" fill="var(--muted)">${{t>=0?'+':''}}${{t.toFixed(2)}}</text>`;
      }});

      const wCg = Math.max(2, Math.abs(cg) * scale);
      const xCg = cg >= 0 ? zeroX : zeroX - wCg;
      svg += `<text x="14" y="54" font-family="ui-monospace,monospace" font-size="12" fill="var(--text)">Mean (${{state.dec}})</text>`;
      svg += `<rect x="${{xCg.toFixed(1)}}" y="40" width="${{wCg.toFixed(1)}}" height="15" rx="3" fill="var(--accent)"/>`;
      if (state.scope === 'all' && r.cellgemma_pearson_ci95) {{
        const c1 = zeroX + r.cellgemma_pearson_ci95[0] * scale;
        const c2 = zeroX + r.cellgemma_pearson_ci95[1] * scale;
        svg += `<line x1="${{c1.toFixed(1)}}" y1="47.5" x2="${{c2.toFixed(1)}}" y2="47.5" stroke="var(--text)" stroke-width="2"/>`;
      }}
      svg += `<text x="770" y="52" font-family="ui-monospace,monospace" font-size="12" fill="var(--accent)">CG: ${{cg>=0?'+':''}}${{cg.toFixed(4)}}</text>`;

      const wD0 = Math.max(2, Math.abs(d0) * scale);
      const xD0 = d0 >= 0 ? zeroX : zeroX - wD0;
      svg += `<rect x="${{xD0.toFixed(1)}}" y="61" width="${{wD0.toFixed(1)}}" height="15" rx="3" fill="var(--null)"/>`;
      svg += `<text x="770" y="73" font-family="ui-monospace,monospace" font-size="12" fill="var(--muted)">D0: ${{d0>=0?'+':''}}${{d0.toFixed(4)}}</text>`;

      svg += `<text x="14" y="116" font-family="ui-monospace,monospace" font-size="12" fill="var(--muted)">Patient Cells (${{cells.length}})</text>`;
      cells.forEach((c, idx) => {{
        const cr = c.r_by_dec[state.dec].cg;
        const cx = Math.max(150, Math.min(755, zeroX + cr * scale));
        const jitter = ((idx % 5) - 2) * 5;
        const cy = 112 + jitter;
        const sel = c.idx === state.cellIdx;
        const dotCol = sel ? '#F59E0B' : (c.donor && DONOR_COLORS[c.donor] ? DONOR_COLORS[c.donor] : 'var(--accent)');
        svg += `<circle cx="${{cx.toFixed(1)}}" cy="${{cy}}" r="${{sel?6.5:3.8}}" fill="${{dotCol}}" stroke="${{sel?'var(--text)':'none'}}" stroke-width="1.5" opacity="${{sel?1:0.7}}" style="cursor:pointer;" onclick="selectCell(${{c.idx}})"/>`;
      }});
      svg += `</svg>`;
      document.getElementById('canvasA').innerHTML = svg;
    }}

    function renderCanvasB() {{
      const key = (state.cohort === 'oscc' ? 'oscc_pemt/' : 'periodontitis_immune/') + state.dec;
      const pts = PAYLOAD.scatter_top100[key] || [];
      const w = 920, h = 340, padL = 72, padR = 28, padT = 46, padB = 46;
      const plotW = w - padL - padR, plotH = h - padT - padB;
      const maxAbsX = Math.max(0.5, ...pts.map(p => Math.abs(p.true))) * 1.1;
      const maxAbsY = Math.max(0.08, ...pts.map(p => Math.max(Math.abs(p.cg), Math.abs(p.d0)))) * 1.18;
      const cx0 = padL + plotW / 2, cy0 = padT + plotH / 2;
      const sx = v => cx0 + (v / maxAbsX) * (plotW / 2);
      const sy = v => cy0 - (v / maxAbsY) * (plotH / 2);

      let svg = `<svg class="full-svg" viewBox="0 0 ${{w}} ${{h}}" style="background:var(--surface);border-radius:8px;">`;
      svg += `<rect x="${{cx0}}" y="${{padT}}" width="${{plotW/2}}" height="${{plotH/2}}" fill="rgba(16,185,129,0.06)"/>`;
      svg += `<rect x="${{padL}}" y="${{cy0}}" width="${{plotW/2}}" height="${{plotH/2}}" fill="rgba(15,118,110,0.06)"/>`;
      svg += `<text x="${{w-padR-8}}" y="${{padT+16}}" text-anchor="end" font-family="ui-monospace,monospace" font-size="10" fill="var(--up)">Concordant Up (+/+)</text>`;
      svg += `<text x="${{padL+8}}" y="${{h-padB-8}}" font-family="ui-monospace,monospace" font-size="10" fill="var(--accent)">Concordant Down (-/-)</text>`;
      svg += `<text x="${{padL+8}}" y="${{padT+16}}" font-family="ui-monospace,monospace" font-size="10" fill="var(--muted)">Discordant (-/+)</text>`;

      svg += `<line x1="${{padL}}" y1="${{cy0}}" x2="${{w-padR}}" y2="${{cy0}}" stroke="var(--border-strong)" stroke-dasharray="3 3"/>`;
      svg += `<line x1="${{cx0}}" y1="${{padT}}" x2="${{cx0}}" y2="${{h-padB}}" stroke="var(--border-strong)" stroke-dasharray="3 3"/>`;

      [-maxAbsX, -maxAbsX/2, 0, maxAbsX/2, maxAbsX].forEach(tx => {{
        const x = sx(tx);
        svg += `<text x="${{x.toFixed(1)}}" y="${{h-padB+16}}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="10" fill="var(--muted)">${{tx.toFixed(1)}}</text>`;
      }});
      [-maxAbsY, -maxAbsY/2, 0, maxAbsY/2, maxAbsY].forEach(ty => {{
        const y = sy(ty);
        svg += `<text x="${{padL-8}}" y="${{(y+3.5).toFixed(1)}}" text-anchor="end" font-family="ui-monospace,monospace" font-size="10" fill="var(--muted)">${{ty.toFixed(2)}}</text>`;
      }});

      const placedBoxes = [];
      const canPlace = (x, y, tw, th) => {{
        if (x < padL + 2 || x + tw > w - padR - 2 || y - th < padT + 18 || y > h - padB - 14) return false;
        for (const b of placedBoxes) {{
          if (x < b.x + b.w && x + tw > b.x && y - th < b.y && y > b.y - b.h) return false;
        }}
        placedBoxes.push({{ x, y, w: tw, h: th }});
        return true;
      }};

      const labelSet = state.cohort === 'oscc'
        ? new Set(["S100A2", "KRT17", "KRT14", "SLPI", "KRT19", "CDH1"])
        : new Set(["S100A8", "SOD2", "HLA-DRA", "FCER1G", "CD74"]);

      pts.forEach(p => {{
        if (state.scatterOverlay) {{
          svg += `<circle cx="${{sx(p.true).toFixed(1)}}" cy="${{sy(p.d0).toFixed(1)}}" r="3" fill="var(--null)" opacity="0.55"/>`;
        }}
        const cx = sx(p.true), cy = sy(p.cg);
        const hi = labelSet.has(p.g) || Boolean(GENE_ROLES[p.g]);
        svg += `<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{hi?5.2:3.2}}" fill="${{labelSet.has(p.g)?'var(--warn)':(hi?'#38BDF8':'var(--accent)')}}" opacity="0.88" style="cursor:pointer;" onclick="showScatter('${{p.g}}',${{p.true}},${{p.cg}},${{p.d0}})" onmouseover="showScatter('${{p.g}}',${{p.true}},${{p.cg}},${{p.d0}})"/>`;
        if (labelSet.has(p.g)) {{
          const lw = p.g.length * 7 + 6;
          if (canPlace(cx + 7, cy - 4, lw, 12)) {{
            svg += `<text x="${{(cx+7).toFixed(1)}}" y="${{(cy-4).toFixed(1)}}" font-family="ui-monospace,monospace" font-size="10.5" font-weight="700" fill="var(--text)">${{p.g}}</text>`;
          }} else if (canPlace(cx - lw - 6, cy + 12, lw, 12)) {{
            svg += `<text x="${{(cx-lw-6).toFixed(1)}}" y="${{(cy+12).toFixed(1)}}" font-family="ui-monospace,monospace" font-size="10.5" font-weight="700" fill="var(--text)">${{p.g}}</text>`;
          }}
        }}
      }});

      svg += `<text x="${{cx0}}" y="${{h-8}}" text-anchor="middle" font-size="11" font-weight="600" fill="var(--muted)">True Biopsy Log-Delta (GSE103322 / GSE164241)</text>`;
      svg += `<text x="14" y="20" font-size="11" font-weight="600" fill="var(--muted)">Stage 2 Decoded Log-Delta (Independent Y-Axis)</text>`;
      svg += `</svg>`;
      svg += `<div style="font-size:11.5px;color:var(--muted);margin-top:6px;">Stage 1 captures true directional shifts on landmark genes (S100A2, KRT17, KRT14 in OSCC; S100A8, SOD2 in Periodontitis), while Stage 2 petri-dish decoders compress amplitude ~15-20x (+-0.3 vs +-6.0 log-units in primary human biopsies).</div>`;
      document.getElementById('canvasB').innerHTML = svg;
    }}

    function showScatter(g, t, cg, d0) {{
      const info = GENE_ROLES[g] ? ` | ${{GENE_ROLES[g].role}}` : '';
      document.getElementById('scatterTip').textContent = `${{g}}: True=${{t.toFixed(3)}} | CellGemma=${{cg.toFixed(3)}} | Delta_0=${{d0.toFixed(3)}}${{info}}`;
    }}

    function renderCanvasC() {{
      const c = PAYLOAD.cells[state.cohort][state.cellIdx];
      const pill = (g, dir) => {{
        const info = GENE_ROLES[g];
        const cls = (dir === '+' ? 'up' : 'down') + (state.selectedGene === g ? ' selected' : '');
        return `<span class="pill ${{cls}}" style="cursor:pointer;" onclick="selectGene('${{g}}')">${{dir}}${{g}}${{info?' *':''}}</span>`;
      }};
      const ups = c.up.map(g => pill(g, '+')).join('');
      const downs = c.down.map(g => pill(g, '-')).join('');
      const rInfo = c.r_by_dec[state.dec];
      document.getElementById('canvasC').innerHTML =
        `<div style="font-size:12px;color:var(--muted);margin-bottom:8px;">Cell #${{c.idx}}${{c.donor?' (Donor '+c.donor+')':''}} | r=${{rInfo.cg.toFixed(4)}} vs Delta_0=${{rInfo.d0.toFixed(4)}} | ${{c.n_up}} up, ${{c.n_down}} down (* = annotated oral pathology gene)</div>` +
        `<div>${{ups}}</div><div style="margin-top:4px;">${{downs}}</div>`;
    }}

    function renderDonorChart() {{
      const pRows = PAYLOAD.donor_breakdown["periodontitis_immune/parse"] || [];
      const dRows = PAYLOAD.donor_breakdown["periodontitis_immune/dong"] || [];
      const allRows = [
        ...pRows.map(d => ({{ label: `${{d.donor}} (parse, n=${{d.n_cells}})`, ...d }})),
        ...dRows.map(d => ({{ label: `${{d.donor}} (dong, n=${{d.n_cells}})`, ...d }}))
      ];
      const w = 920, h = 230, zeroX = 330, scale = 1500;
      let svg = `<svg class="full-svg" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Per-donor breakdown">`;
      svg += `<circle cx="240" cy="14" r="5" fill="var(--accent)"/><text x="252" y="18" font-size="11" fill="var(--text)">CellGemma Mean (+-1 SD)</text>`;
      svg += `<rect x="425" y="9" width="10" height="10" fill="var(--null)"/><text x="441" y="18" font-size="11" fill="var(--muted)">Delta_0 Baseline</text>`;
      svg += `<line x1="${{zeroX}}" y1="30" x2="${{zeroX}}" y2="190" stroke="var(--border-strong)" stroke-dasharray="4 3"/>`;
      [-0.05, 0.00, 0.05, 0.10, 0.15, 0.20, 0.25].forEach(t => {{
        const tx = zeroX + t * scale;
        svg += `<line x1="${{tx}}" y1="190" x2="${{tx}}" y2="195" stroke="var(--muted)"/>`;
        svg += `<text x="${{tx}}" y="212" text-anchor="middle" font-family="ui-monospace,monospace" font-size="10.5" fill="var(--muted)">${{t>=0?'+':''}}${{t.toFixed(2)}}</text>`;
      }});
      allRows.forEach((d, idx) => {{
        const y = 44 + idx * 25;
        const xc = zeroX + d.cg_mean * scale;
        const xd = zeroX + d.d0_mean * scale;
        const x1 = zeroX + (d.cg_mean - d.cg_sd) * scale;
        const x2 = zeroX + (d.cg_mean + d.cg_sd) * scale;
        svg += `<text x="12" y="${{y+4}}" font-family="ui-monospace,monospace" font-size="11.5" fill="var(--text)">${{d.label}}</text>`;
        svg += `<line x1="${{x1.toFixed(1)}}" y1="${{y}}" x2="${{x2.toFixed(1)}}" y2="${{y}}" stroke="var(--accent)" stroke-width="2" opacity="0.6"/>`;
        svg += `<circle cx="${{xc.toFixed(1)}}" cy="${{y}}" r="5" fill="var(--accent)"/>`;
        svg += `<rect x="${{(xd-4).toFixed(1)}}" y="${{y-4}}" width="8" height="8" fill="var(--null)"/>`;
        svg += `<text x="735" y="${{y+4}}" font-family="ui-monospace,monospace" font-size="11" fill="var(--muted)">CG=${{d.cg_mean.toFixed(4)}} | D0=${{d.d0_mean.toFixed(4)}}</text>`;
      }});
      svg += `</svg>`;
      document.getElementById('donorChart').innerHTML = svg;
    }}

    function renderAll() {{ renderTelemetry(); renderCellMap(); renderCanvasA(); renderCanvasB(); renderCanvasC(); }}
    function setMode(tech) {{
      document.getElementById('plainView').classList.toggle('hidden', tech);
      document.getElementById('techView').classList.toggle('hidden', !tech);
      document.getElementById('btnStudioTab').classList.toggle('active', !tech);
      document.getElementById('btnAuditTab').classList.toggle('active', tech);
    }}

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
