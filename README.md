# OralCell-Perturb-Bench

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero_banner_dark.svg">
    <img src="assets/hero_banner_light.svg" alt="OralCell-Perturb-Bench: five-stage workflow and headline metrics" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://drcirosmith.github.io/OralCell-Perturb-Bench/"><img src="https://img.shields.io/badge/Interactive%20Studio-GitHub%20Pages-0F766E?style=for-the-badge" alt="Interactive Studio"></a>
  <a href="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml"><img src="https://github.com/DrCiroSmith/OralCell-Perturb-Bench/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

## The 15-second answer

I asked whether `google/cellgemma-e4b` can predict how real human oral cells shift in disease, with no fine-tuning, on primary oral squamous cell carcinoma (`GSE103322`, p-EMT malignant cells) and severe periodontitis (`GSE164241`, `PTPRC+` gingival leukocytes). The answer splits in two:

1. **Stage 1 passes.** The gene tokens CellGemma emits are not random: they beat 100 of 100 gene-shuffle permutations (`p = 0.0099`) in 4 of 4 setups and recover recognisable oral biology.
2. **Stage 2 fails as a quantitative predictor.** Decoded per-cell Pearson r stays between `0.0117` and `0.1343` (r squared at most `0.0180`). On `parse`, the do-nothing `Delta_0` control (`0.1868`) beats CellGemma (`0.1343`); on the other three setups CellGemma leads by only `0.0067` to `0.1065`. Decoded amplitudes are compressed up to 22.7x versus the biopsy (peak `8.05` versus `0.354`, OSCC `tahoe`).

**Who is this for, and what input does it need?** Translational oral oncology and periodontal drug-discovery teams. The input is sequenced single-cell RNA (`scRNA-seq`, 19,720 genes per cell) from a biopsy or gingival tissue sample. It is not a chairside camera, saliva strip, or diagnostic device.

## Stage 1 biology recovered from cached tokens

Counts are cells whose exported signed tokens contain the marker in the stated direction.

| Cohort | Marker | Direction | Cells |
| :--- | :--- | :---: | ---: |
| GSE103322 OSCC | `MMP1` | `+UP` | 5 / 50 |
| GSE103322 OSCC | `SERPINE2` | `+UP` | 4 / 50 |
| GSE103322 OSCC | `CDH1` | `-DOWN` | 14 / 50 |
| GSE103322 OSCC | `EPCAM` | `-DOWN` | 19 / 50 |
| GSE103322 OSCC | `DSP` | `-DOWN` | 24 / 50 |
| GSE103322 OSCC | `KRT17` | `-DOWN` | 28 / 50 |
| GSE103322 OSCC | `KRT19` | `-DOWN` | 18 / 50 |
| GSE164241 Periodontitis | `CXCL13` | `+UP` | 5 / 60 |
| GSE164241 Periodontitis | `MZB1` | `+UP` | 7 / 60 |
| GSE164241 Periodontitis | `HLA-A` | `+UP` | 48 / 60 |
| GSE164241 Periodontitis | `HLA-B` | `+UP` | 48 / 60 |
| GSE164241 Periodontitis | `HLA-C` | `+UP` | 38 / 60 |
| GSE164241 Periodontitis | `S100A8` | `+UP` | 22 / 60 |
| GSE164241 Periodontitis | `S100A9` | `+UP` | 22 / 60 |
| GSE164241 Periodontitis | `NFKBIA` | `+UP` | 32 / 60 |

## Pipeline

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/fig2_stage1_stage2_architecture_dark.svg">
    <img src="assets/fig2_stage1_stage2_architecture_light.svg" alt="Five-stage pipeline from oral biopsy to falsification gate" width="100%">
  </picture>
</p>

## Live benchmark results

| Cohort | Decoder | Cells | CellGemma r (95% CI) | Delta_0 r | Top-100 DEG r (CG / D0) | Donor-level r (mean, range) | Perm p |
| :--- | :--- | ---: | :---: | ---: | :---: | :---: | ---: |
| GSE103322 OSCC p-EMT | `sciplex` | 50 | `0.0522` (`0.0456` to `0.0583`) | `0.0361` | `-0.0020` / `0.0211` | not tracked | `0.0099` |
| GSE103322 OSCC p-EMT | `tahoe` | 50 | `0.0263` (`0.0138` to `0.0377`) | `-0.0802` | `0.0632` / `0.0097` | not tracked | `0.0099` |
| GSE164241 Periodontitis | `dong` | 60 | `0.0117` (`0.0017` to `0.0215`) | `0.0051` | `-0.1392` / `-0.2620` | `0.0117` (`-0.0094` to `0.0240`, N = 3) | `0.0099` |
| GSE164241 Periodontitis | `parse` | 60 | `0.1343` (`0.1217` to `0.1462`) | `0.1868` | `0.1234` / `0.1586` | `0.1343` (`0.1070` to `0.1559`, N = 3) | `0.0099` |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/fig1_cohort_vs_null_dark.svg">
    <img src="assets/fig1_cohort_vs_null_light.svg" alt="CellGemma E4B versus Delta_0 with 95% confidence intervals" width="100%">
  </picture>
</p>

## Glossary

- **Pearson r:** agreement between the predicted and the true 19,720-gene log-expression delta (1 is perfect, 0 is no linear agreement).
- **Delta_0:** the do-nothing control. It emits zero gene tokens, so the decoder returns only its average training shift. A model must beat it to justify its compute.
- **Perm p:** CellGemma's gene names are shuffled 100 times; `p = (k + 1) / (n + 1)` where `k` counts shuffles that score at least as well.
- **sciplex, tahoe:** Stage 2 decoders trained on in vitro epithelial cancer drug screens (paired with OSCC).
- **dong, parse:** Stage 2 decoders trained on in vitro PBMC cytokine stimulation (paired with periodontitis).

## Red-team audit and limitations

1. **Donor pseudoreplication.** The 60 periodontitis input cells come from 3 healthy donors (GSM5005048, GSM5005049, GSM5005051), 20 cells each. Cell-level bootstrap intervals understate donor-level variance; the studio plots every donor separately.
2. **Out-of-distribution domain shift.** All four decoders learned 24-hour in vitro perturbations, not chronic in vivo disease states. Peak amplitude compression spans 1.8x to 69.9x across setups (6.0x to 211x at the 99th percentile).
3. **Compositional confounding.** The periodontitis target delta compares unpaired healthy and diseased leukocyte pools, so it mixes cell-type proportion shifts with cell-intrinsic change.
4. **Correlation dilution and token horizon.** Correlations run over all 19,720 genes, and `max_completion_tokens = 256` caps Stage 1 at roughly 128 signed tokens per cell.

## Reproduce

```bash
pip install -e ".[dev]"
pytest -v
python scripts/build_docs_and_site.py
```

The build reads only cached results; it makes no model, GPU, or network call.

**Provenance:** `run_id = d800bf55-da91-48d6-94c2-c9c82b1395a5`, `dataset_sha256 = 7ca975910508b4f651df63d49d6eac0b44a4d79c4ffa53f1c4a243a169026427`, `total_tokens = 245,869`, `cache_hits = 110`, `live_http_calls = 0`, `laptop_gpu_watts = 0`.
