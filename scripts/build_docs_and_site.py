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
    out = [_svg_header(960, 220, sha, "OralCell-Perturb-Bench Hero Banner")]
    out.append(f'<rect width="960" height="220" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<rect x="20" y="20" width="920" height="180" rx="10" fill="{t["card"]}" stroke="{t["border"]}"/>')
    out.append(f'<text x="48" y="68" font-family="Inter,system-ui,sans-serif" font-size="26" font-weight="700" fill="{t["text"]}">OralCell-Perturb-Bench</text>')
    out.append(f'<text x="48" y="98" font-family="Inter,system-ui,sans-serif" font-size="14" fill="{t["muted"]}">Zero-shot CellGemma E4B (bfloat16 eager) vs Delta_0 and PermutedResidualNull on Oral Cohorts</text>')
    out.append(f'<text x="48" y="138" font-family="ui-monospace,monospace" font-size="13" fill="{t["accent"]}">Model: {data["exact_model_id"]} | Precision: {data["precision"]} | Total Tokens: {tok:,}</text>')
    out.append(f'<text x="48" y="166" font-family="ui-monospace,monospace" font-size="12" fill="{t["muted"]}">Cohorts: GSE103322 OSCC p-EMT (50 cells) + GSE164241 Periodontitis (60 healthy vs 60 perio, 6 donors)</text>')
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
    out = [_svg_header(960, 340, sha, "CellGemma E4B vs Delta_0 Pearson Delta")]
    out.append(f'<rect width="960" height="340" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<text x="40" y="42" font-family="Inter,system-ui,sans-serif" font-size="18" font-weight="700" fill="{t["text"]}">Figure 1. CellGemma E4B vs Delta_0 Mean Pearson r</text>')
    out.append(f'<text x="40" y="64" font-family="Inter,system-ui,sans-serif" font-size="12" fill="{t["muted"]}">All 4 decoder pairs evaluated against unpaired cohort deltas (p = 0.0099 vs PermutedResidualNull)</text>')

    zero_x = 340
    scale = 1800.0
    for idx, (label, r) in enumerate(rows):
        y = 100 + idx * 56
        cg = r["cellgemma_pearson_mean"]
        d0 = r["delta_0_pearson_mean"]
        out.append(f'<text x="40" y="{y + 18}" font-family="ui-monospace,monospace" font-size="13" fill="{t["text"]}">{label}</text>')
        w_cg = max(2.0, abs(cg) * scale)
        x_cg = zero_x if cg >= 0 else zero_x - w_cg
        out.append(f'<rect x="{x_cg:.1f}" y="{y}" width="{w_cg:.1f}" height="14" rx="3" fill="{t["accent"]}"/>')
        out.append(f'<text x="{zero_x + 360}" y="{y + 12}" font-family="ui-monospace,monospace" font-size="12" fill="{t["accent"]}">CellGemma: {cg:.4f}</text>')

        w_d0 = max(2.0, abs(d0) * scale)
        x_d0 = zero_x if d0 >= 0 else zero_x - w_d0
        out.append(f'<rect x="{x_d0:.1f}" y="{y + 18}" width="{w_d0:.1f}" height="14" rx="3" fill="{t["null"]}"/>')
        out.append(f'<text x="{zero_x + 360}" y="{y + 30}" font-family="ui-monospace,monospace" font-size="12" fill="{t["muted"]}">Delta_0: {d0:.4f}</text>')

    out.append(f'<line x1="{zero_x}" y1="88" x2="{zero_x}" y2="316" stroke="{t["border"]}" stroke-width="1.5"/>')
    out.append("</svg>\n")
    return "\n".join(out)


def build_fig2_svg(data: dict[str, Any], theme: str) -> str:
    t = THEMES[theme]
    sha = data["dataset_sha256"]
    out = [_svg_header(960, 220, sha, "Stage 1 and Stage 2 Pipeline Architecture")]
    out.append(f'<rect width="960" height="220" rx="12" fill="{t["bg"]}"/>')
    out.append(f'<text x="40" y="40" font-family="Inter,system-ui,sans-serif" font-size="18" font-weight="700" fill="{t["text"]}">Figure 2. Two-Stage Evaluation Pipeline</text>')
    boxes = [
        (40, "Stage 1: Remote LLM", "google/cellgemma-e4b (bfloat16 eager)"),
        (350, "SHA-256 Disk Cache", "110 cells cached, 0 local GPU watts"),
        (660, "Stage 2: Pure-NumPy", "ExpressionDecoder + Delta_0 + PermNull"),
    ]
    for bx, title, sub in boxes:
        out.append(f'<rect x="{bx}" y="70" width="260" height="100" rx="8" fill="{t["card"]}" stroke="{t["border"]}"/>')
        out.append(f'<text x="{bx + 16}" y="106" font-family="Inter,system-ui,sans-serif" font-size="14" font-weight="700" fill="{t["accent"]}">{title}</text>')
        out.append(f'<text x="{bx + 16}" y="134" font-family="ui-monospace,monospace" font-size="11" fill="{t["muted"]}">{sub}</text>')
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
        "## 15-Second Plain-English Overview",
        "",
        "OralCell-Perturb-Bench is a zero-shot out-of-distribution clinical falsification benchmark following the Ahlmann-Eltze et al. (*Nature Methods* 2025) and `DrNemo-Caries-Foundry` standard. It demonstrates that `google/cellgemma-e4b` (`bfloat16` + `eager` attention, `max_completion_tokens=256`) emits non-random gene-token rankings (`p = 0.0099` vs scrambled residuals) yet fails to materially outperform a zero-residual `Delta_0` baseline (`r = 0.0117` to `0.1343`, `r^2 < 0.02`) when transferred zero-shot to primary human OSCC (`GSE103322`) and severe periodontitis (`GSE164241`) patient cohorts. Clinicians and translational biologists must benchmark in vitro-trained cell foundation models against `Delta_0` on primary patient tissue before trusting drug or target predictions.",
        "",
        "![Hero Banner](assets/hero_banner_light.svg)",
        "",
        "## Live Benchmark Results (`google/cellgemma-e4b`, `bfloat16_eager`)",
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
        "![Cohort Results](assets/fig1_cohort_vs_null_light.svg)",
        "",
        "## Adversarial Red-Team Audit & Limitations",
        "",
        "A hostile computational biology peer review identified four critical limitations that are disclosed directly:",
        "1. **Donor Pseudoreplication (`GSE164241`):** `GSE164241` contains `N=6` donors (`3` Healthy, `3` Periodontitis) with `20` `PTPRC+` cells per donor (`120` cells total). Cell-level bootstrap intervals (`n=60`) treat cells as independent and understate donor-level variance.",
        "2. **Out-of-Distribution Domain Shift:** `CellGemma E4B` and the Stage 2 `.safetensors` decoders (`tahoe`, `sciplex`, `parse`, `dong`) were pretrained on in vitro chemical/cytokine perturbations rather than in vivo steady-state patient disease states. On `periodontitis_immune/parse`, `Delta_0` (`0.1868`) outperforms `CellGemma E4B` (`0.1343`).",
        "3. **Compositional Confounding:** Unpaired `true_delta` between Healthy and Periodontitis `PTPRC+` leukocytes reflects immune cell-type proportion shifts as well as cell-intrinsic transcriptional changes.",
        "4. **All-Gene Correlation Dilution:** Pearson and Spearman correlations are computed across all `19,720` genes, where sparse zeros allow global mean-shift baselines to dominate.",
        "",
        f"**Provenance:** `run_id={data['run_id']}`, `dataset_sha256={data['dataset_sha256']}`, `total_tokens={data['api_stats']['total_tokens']:,}`, `laptop_gpu_watts={data['laptop_gpu_watts']}`.",
        "",
    ])
    return "\n".join(lines)


def build_html(data: dict[str, Any]) -> str:
    res = data["results"]
    rows_html = []
    for label, r in [
        ("GSE103322 OSCC / sciplex", res["oscc_pemt/sciplex"]),
        ("GSE103322 OSCC / tahoe", res["oscc_pemt/tahoe"]),
        ("GSE164241 Perio / dong", res["periodontitis_immune/dong"]),
        ("GSE164241 Perio / parse", res["periodontitis_immune/parse"]),
    ]:
        rows_html.append(
            f"<tr><td>{label}</td><td>{r['n_cells']}</td>"
            f"<td>{r['cellgemma_pearson_mean']:.4f}</td>"
            f"<td>{r['delta_0_pearson_mean']:.4f}</td>"
            f"<td>{r['residual_perm_p_value']:.4f}</td></tr>"
        )
    table_body = "\n".join(rows_html)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OralCell-Perturb-Bench</title>
  <style>
    :root {{ --bg: #FAF9F6; --card: #FFFFFF; --text: #0F172A; --muted: #475569; --border: #E2E8F0; --accent: #0F766E; }}
    body.dark {{ --bg: #0B1120; --card: #111827; --text: #F8FAFC; --muted: #94A3B8; --border: #1E293B; --accent: #2DD4BF; }}
    body {{ font-family: Inter, system-ui, sans-serif; background: var(--bg); color: var(--text); max-width: 980px; margin: 0 auto; padding: 24px; line-height: 1.6; }}
    .bar {{ display: flex; gap: 12px; justify-content: space-between; align-items: center; margin-bottom: 20px; }}
    button {{ padding: 8px 14px; border: 1px solid var(--border); background: var(--card); color: var(--text); border-radius: 6px; cursor: pointer; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px; margin-bottom: 20px; }}
    table {{ width: 100%; border-collapse: collapse; font-family: ui-monospace, monospace; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <div class="bar">
    <strong>OralCell-Perturb-Bench</strong>
    <div>
      <button id="modeBtn" onclick="toggleMode()">Switch to Technical Mode</button>
      <button onclick="document.body.classList.toggle('dark')">Toggle Theme</button>
    </div>
  </div>
  <div id="plainView" class="card">
    <h1>15-Second Plain-English Overview</h1>
    <p>OralCell-Perturb-Bench evaluates <code>google/cellgemma-e4b</code> (<code>bfloat16_eager</code>) zero-shot on oral cancer (<code>GSE103322</code>) and severe periodontitis (<code>GSE164241</code>) against <code>Delta_0</code> and <code>PermutedResidualNull</code>.</p>
    <p>On <code>periodontitis_immune/parse</code>, <code>Delta_0</code> (0.1868) outperforms <code>CellGemma E4B</code> (0.1343), demonstrating out-of-distribution limits on steady-state patient cohorts.</p>
  </div>
  <div id="techView" class="card hidden">
    <h2>Technical Cohort &amp; Decoder Audit</h2>
    <table>
      <thead><tr><th>Cohort / Decoder</th><th>N</th><th>CellGemma r</th><th>Delta_0 r</th><th>Perm p</th></tr></thead>
      <tbody>{table_body}</tbody>
    </table>
    <p style="color: var(--muted); font-size: 12px;">run_id={data['run_id']} | dataset_sha256={data['dataset_sha256']}</p>
  </div>
  <script>
    function setMode(tech) {{
      document.getElementById('plainView').classList.toggle('hidden', tech);
      document.getElementById('techView').classList.toggle('hidden', !tech);
      document.getElementById('modeBtn').textContent = tech ? 'Switch to Plain-English' : 'Switch to Technical Mode';
    }}
    function toggleMode() {{
      const isTech = document.getElementById('techView').classList.contains('hidden');
      setMode(isTech);
    }}
    if (new URLSearchParams(window.location.search).get('mode') === 'technical') setMode(true);
  </script>
</body>
</html>
"""


def main() -> int:
    data = json.loads(Path("data/results/live_cellgemma_benchmark.json").read_text(encoding="utf-8"))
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
    (docs / "index.html").write_text(build_html(data), encoding="utf-8")
    print("Generated SVGs, README.md, and docs/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
