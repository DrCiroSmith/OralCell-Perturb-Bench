# OralCell-Perturb-Bench

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero_banner_dark.svg">
    <img src="assets/hero_banner_light.svg" alt="OralCell-Perturb-Bench Hero Banner" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://drcirosmith.github.io/OralCell-Perturb-Bench/"><img src="https://img.shields.io/badge/Interactive%20Studio-GitHub%20Pages-0F766E?style=for-the-badge" alt="Interactive Studio"></a>
  <a href="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml"><img src="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

## 15-Second Plain-English Overview

OralCell-Perturb-Bench is a zero-shot out-of-distribution clinical falsification benchmark following the Ahlmann-Eltze et al. (*Nature Methods* 2025) and `DrNemo-Caries-Foundry` standard. It demonstrates that `google/cellgemma-e4b` (`bfloat16` + `eager` attention, `max_completion_tokens=256`) emits non-random gene-token rankings (`p = 0.0099` vs scrambled residuals) yet fails to materially outperform a zero-residual `Delta_0` baseline (`r = 0.0117` to `0.1343`, `r^2 < 0.02`) when transferred zero-shot to primary human OSCC (`GSE103322`) and severe periodontitis (`GSE164241`) patient cohorts.

**Who Uses This & What Input Does It Require?** `CellGemma` is NOT a chairside camera or saliva strip. It requires sequenced single-cell RNA (`scRNA-seq`, ~19,720 mRNA counts/cell) from a clinical oral biopsy or gingival tissue sample, and serves translational oral oncology and periodontal drug-discovery teams screening candidate therapies before wet-lab validation.

## Built-In Visual Legend & Plain-English Glossary

- **Pearson `r` (`-1.0` to `+1.0`):** Measures how closely the AI's predicted 19,720-gene shift matches the real patient biopsy shift (`1.0` = perfect match, `0.0` = no linear match).
- **`Delta_0` (The Do-Nothing Baseline):** A sanity-check control that predicts zero cellular perturbation (`0` gene tokens changed), passing only the decoder's baseline offset. Any AI model must beat `Delta_0` to justify its compute.
- **`PermutedResidualNull` (`Perm p = 0.0099`):** Shuffles `CellGemma`'s predicted gene names 100 times at random (`p = (k+1)/(n+1)`). Winning here proves `CellGemma` learned real human gene co-regulation rather than random noise.
- **`sciplex` & `tahoe`:** In vitro cancer cell lines treated with small-molecule oncology drugs (paired here with `OSCC` oral cancer).
- **`dong` & `parse`:** In vitro human immune leukocytes stimulated with cytokines (paired here with `Periodontitis` gingival immune cells).

## Pipeline & Live Benchmark Results (`google/cellgemma-e4b`, `bfloat16_eager`)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/fig2_stage1_stage2_architecture_dark.svg">
    <img src="assets/fig2_stage1_stage2_architecture_light.svg" alt="Pipeline Architecture" width="100%">
  </picture>
</p>

| Cohort | Decoder | N Cells | CellGemma r | Delta_0 r | Top-100 DEG r (CG / D0) | Donor r (Mean, Range) | Perm p |
| :--- | :--- | ---: | ---: | ---: | :---: | :---: | ---: |
| GSE103322 OSCC p-EMT | `sciplex` | 50 | `0.0522` | `0.0361` | `-0.0020` / `0.0211` | N/A (untracked) | `0.0099` |
| GSE103322 OSCC p-EMT | `tahoe` | 50 | `0.0263` | `-0.0802` | `0.0632` / `0.0097` | N/A (untracked) | `0.0099` |
| GSE164241 Periodontitis | `dong` | 60 | `0.0117` | `0.0051` | `-0.1392` / `-0.2620` | `0.0117` (`-0.0094`..`0.0240`, N=3) | `0.0099` |
| GSE164241 Periodontitis | `parse` | 60 | `0.1343` | `0.1868` | `0.1234` / `0.1586` | `0.1343` (`0.1070`..`0.1559`, N=3) | `0.0099` |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/fig1_cohort_vs_null_dark.svg">
    <img src="assets/fig1_cohort_vs_null_light.svg" alt="CellGemma vs Delta_0" width="100%">
  </picture>
</p>

## Adversarial Red-Team Audit & Limitations

1. **Donor Pseudoreplication (`GSE164241`):** `GSE164241` contains `N=6` donors (`3` Healthy, `3` Periodontitis) with `20` `PTPRC+` cells per donor (`120` cells total). Cell-level bootstrap intervals (`n=60`) treat cells as independent and understate donor-level variance.
2. **Out-of-Distribution Domain Shift:** `CellGemma E4B` and the Stage 2 `.safetensors` decoders (`tahoe`, `sciplex`, `parse`, `dong`) were pretrained on in vitro chemical/cytokine perturbations rather than in vivo steady-state patient disease states. On `periodontitis_immune/parse`, `Delta_0` (`0.1868`) outperforms `CellGemma E4B` (`0.1343`).
3. **Compositional Confounding:** Unpaired `true_delta` between Healthy and Periodontitis `PTPRC+` leukocytes reflects immune cell-type proportion shifts as well as cell-intrinsic transcriptional changes.
4. **All-Gene Correlation Dilution & 256-Token Horizon:** Pearson and Spearman correlations are computed across all `19,720` genes, and `max_completion_tokens=256` caps Stage 1 output at ~128 signed gene tokens per cell.

**Provenance:** `run_id=d800bf55-da91-48d6-94c2-c9c82b1395a5`, `dataset_sha256=7ca975910508b4f651df63d49d6eac0b44a4d79c4ffa53f1c4a243a169026427`, `total_tokens=245,869`, `laptop_gpu_watts=0`.
