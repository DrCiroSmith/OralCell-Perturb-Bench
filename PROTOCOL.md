# OralCell-Perturb-Bench Pre-Registered Protocol

## 1. Purpose and Zero-Watt Cloud-API-First Mandate
I designed `OralCell-Perturb-Bench` to evaluate single-cell perturbation foundation models (`CellGemma E4B` today, `CellGemma 2/3` tomorrow) on human oral biology without downloading multi-gigabyte LLM weights or waking local GPU hardware.

1. **Zero Local GPU:** I never download `google/cellgemma-e4b` (9 to 18 GB) onto this laptop, never allocate local CUDA/VRAM, and never call local Ollama (`:11434`).
2. **Stage 1 (Remote HTTPS `/v1/completions`):** I send raw formatted prompts (`<bos><|turn>user\n...<turn|>\n<|turn>model\n`) to a remote completions endpoint configured in `configs/models.yaml`. Chat templates and system prompts are bypassed so non-conversational gene tokens are preserved verbatim.
3. **Stage 2 (Pure-NumPy `ExpressionDecoder`):** Dataset-specific decoder weights (`decoders/<dataset>/`), `mean_delta_global.json`, and `kg_sentences.json` are tiny (<5 MB) and execute on CPU in under 10 ms using pure NumPy (`BatchNorm1d + Linear + ReLU + exp soft-clamp`).

## 2. Guardrail #1: Human Oral Cells Only
I strictly exclude bacterial and viral transcripts before ranking genes or building prompts. Any transcript with non-human prefixes (for example bacterial locus tags, `MT-` if excluded by panel, or non-HGNC symbols matching microbial patterns) is stripped in the cohort loader.

### Cohort 1: OSCC p-EMT Reversal (`oscc_pemt`)
* **Public Datasets:** Human HPV-negative Oral Squamous Cell Carcinoma (`GSE103322`, `GSE215403`).
* **Target State:** Malignant Partial-EMT cells (`LAMB3`, `SNAI2`, `VIM`, `SERPINE1` high; `CDH1` low).
* **Matched Decoders:** `tahoe`, `sciplex` (epithelial cancer decoders).
* **Perturbation Targets:** Wet-lab-validated p-EMT reversal knockdowns (`EZH2`, `SNAI2`, `BASP1`, `SERPINE1`, `TGFBR1`) and small-molecule SMILES (`Tazemetostat`, `Galunisertib`, `Panobinostat`).

### Cohort 2: Periodontitis Immune (`periodontitis_immune`)
* **Public Datasets:** Human gingival leukocytes in health vs. severe periodontitis (`GSE164241`) and longitudinal pre/post-therapy (`GSE171213`).
* **Matched Decoders:** `parse`, `dong` (PBMC cytokine decoders).
* **Perturbation Targets:** `IL1B`, `IL6`, `TNF`, `IFNG` cytokine perturbations.

## 3. Stage 1 Rank vs. Stage 2 Decoder OOD Separation
I separate evaluation into two decoupled stages so I can diagnose whether failure comes from the LLM gene-rank reasoning (Stage 1) or from out-of-distribution (OOD) shift in the linear/MLP decoder (Stage 2):

1. **Stage 1 (Rank-Space Evaluation):** Compare predicted top-K perturbed gene ranks and directional reversal signatures (for example `CDH1` up, `LAMB3`/`SNAI2`/`VIM`/`SERPINE1` down) directly against held-out wet-lab DEGs using Spearman rank correlation and Recall@K. This requires zero decoder weights.
2. **Stage 2 (Expression-Space Evaluation):** Reconstruct `predicted_expr = baseline + delta` using the pure-NumPy `ExpressionDecoder` and evaluate Pearson Delta (`r` between predicted `delta` and observed `delta`) and MSE/MAE on log-normalized expression. If Stage 1 succeeds while Stage 2 fails, the failure is isolated to decoder OOD calibration rather than foundation-model gene reasoning.

## 4. Pre-Registered Disproof Gates
I separate the two mandatory null contrasts so that `mean_delta_global` scale is never conflated with foundation-model residual reasoning:

1. **Baseline Anchor (`MeanShiftBaseline`, `residual = 0`):** Reports exact `Pearson Delta` (`Delta_0`) and `Spearman Rank` for `baseline = max(0, ctrl + mean_delta_global)`. Any candidate model MUST exceed this floor (`Delta_model - Delta_0 > 0`).
2. **Residual Permutation Null (`PermutedResidualNull`):** Holds `mean_delta_global` intact (`baseline = max(0, ctrl + mean_delta_global)`) and permutes only the residual gene shifts (`+GENE` / `-GENE`) across `N = 100` random perturbations. Under this contrast, `MeanShiftBaseline` (`residual = 0`) sits honestly around `p ~ 0.50 to 1.00`, while a true model must achieve `p = (k + 1) / (n + 1) < 0.05` (`k <= 3` for `n = 100`).
3. **Non-Negativity Invariant:** Every reconstructed expression vector must satisfy `predicted_expr = baseline + delta >= 0` across all genes and all finite inputs.
4. **Biological Directionality:** On Cohort 1 (`oscc_pemt`), p-EMT reversal perturbations must yield positive net `CDH1` shift relative to `SNAI2`/`LAMB3`/`VIM`/`SERPINE1`. On Cohort 2 (`periodontitis_immune`), cytokine perturbations must recover canonical pro-inflammatory / resolution response directionality.

## 5. API-Caching Provenance
Every Stage 1 remote call is hashed using SHA-256 over the canonical JSON serialization of `(model_id, raw_prompt, temperature, top_p, max_tokens, stop)` and persisted to `.cache/api_responses/<sha256>.json`.
* Re-running the benchmark with identical prompts and parameters hits the local disk cache with zero API cost and records `cached: true` and `prompt_sha256` in run metadata.
* Swapping `model_id` or `api_base` in `configs/models.yaml` automatically invalidates prior model hashes and creates distinct provenance records.
