# OralCell-Perturb-Bench

## 15-Second Plain-English Overview

OralCell-Perturb-Bench tests whether `google/cellgemma-e4b` (`bfloat16` + `eager` attention) can predict single-cell gene expression shifts in oral squamous cell carcinoma (`GSE103322`) and severe periodontitis (`GSE164241`) out-of-distribution without fine-tuning. Every prediction is compared against `Delta_0` (a zero-residual baseline) and `PermutedResidualNull` (`N=100` permutations).

![Hero Banner](assets/hero_banner_light.svg)

## Live Benchmark Results (`google/cellgemma-e4b`, `bfloat16_eager`)

| Cohort | Decoder | N Cells | CellGemma Pearson r | Delta_0 Pearson r | Perm p-value | Beats Delta_0 |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| GSE103322 OSCC p-EMT | `sciplex` | 50 | `0.0522` | `0.0361` | `0.0099` | Yes |
| GSE103322 OSCC p-EMT | `tahoe` | 50 | `0.0263` | `-0.0802` | `0.0099` | Yes |
| GSE164241 Periodontitis | `dong` | 60 | `0.0117` | `0.0051` | `0.0099` | Yes |
| GSE164241 Periodontitis | `parse` | 60 | `0.1343` | `0.1868` | `0.0099` | No |

![Cohort Results](assets/fig1_cohort_vs_null_light.svg)

## Adversarial Red-Team Audit & Limitations

A hostile computational biology peer review identified four critical limitations that are disclosed directly:
1. **Donor Pseudoreplication (`GSE164241`):** `GSE164241` contains `N=6` donors (`3` Healthy, `3` Periodontitis) with `20` `PTPRC+` cells per donor (`120` cells total). Cell-level bootstrap intervals (`n=60`) treat cells as independent and understate donor-level variance.
2. **Out-of-Distribution Domain Shift:** `CellGemma E4B` and the Stage 2 `.safetensors` decoders (`tahoe`, `sciplex`, `parse`, `dong`) were pretrained on in vitro chemical/cytokine perturbations rather than in vivo steady-state patient disease states. On `periodontitis_immune/parse`, `Delta_0` (`0.1868`) outperforms `CellGemma E4B` (`0.1343`).
3. **Compositional Confounding:** Unpaired `true_delta` between Healthy and Periodontitis `PTPRC+` leukocytes reflects immune cell-type proportion shifts as well as cell-intrinsic transcriptional changes.
4. **All-Gene Correlation Dilution:** Pearson and Spearman correlations are computed across all `19,720` genes, where sparse zeros allow global mean-shift baselines to dominate.

**Provenance:** `run_id=05d73060-bca8-4ed8-93bb-2ef87a30f138`, `dataset_sha256=7ca975910508b4f651df63d49d6eac0b44a4d79c4ffa53f1c4a243a169026427`, `total_tokens=245,869`, `laptop_gpu_watts=0`.
