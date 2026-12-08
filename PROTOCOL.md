# OralCell-Perturb-Bench Pre-Registered Protocol

> **Status at v1.0.0 (2026-12-08).** Sections 1 to 5 are the protocol as registered on 2026-12-04 (commits `6f66add` and `f707802`) and are kept unedited. What actually ran differs in cohorts, perturbations, endpoints, and serving; every difference, and why, is logged in Section 6. Where they disagree, Section 6 describes the published results.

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

## 6. Protocol Deviations and Executed Scope (v1.0.0)
This log reconciles the registered plan above with the run that produced every published number (`run_id = d800bf55-da91-48d6-94c2-c9c82b1395a5`, `dataset_sha256 = 7ca975910508b4f651df63d49d6eac0b44a4d79c4ffa53f1c4a243a169026427`, `timestamp_utc = 2026-12-05T04:40:16Z`).

### 6.1 Pre-registration versus executed scope

| Item | Registered (Sections 1 to 5) | Executed (v1.0.0) | Reason |
| :--- | :--- | :--- | :--- |
| OSCC cohorts | `GSE103322` and `GSE215403` | `GSE103322` only: 50 p-EMT malignant cells (input) versus 50 non-p-EMT malignant cells (target) | `GSE215403` was not ingested and is deferred to v1.1; one cohort with a within-tumour p-EMT contrast was enough to test the pipeline end to end. |
| Periodontitis cohorts | `GSE164241` and longitudinal `GSE171213` (pre/post therapy) | `GSE164241` only: 60 `PTPRC+` leukocytes from 3 healthy donors (input) versus 60 from 3 different periodontitis donors (target), 20 cells per donor | `GSE171213` was not ingested and is deferred to v1.1. The executed contrast is cross-sectional and unpaired (health versus disease), not pre/post therapy, so it carries donor and cell-type composition effects (README limitations 1 and 4). |
| OSCC perturbations | Gene knockdowns (`EZH2`, `SNAI2`, `BASP1`, `SERPINE1`, `TGFBR1`) and SMILES drugs (`Tazemetostat`, `Galunisertib`, `Panobinostat`) | One free-text state perturbation: reverse p-EMT toward the non-p-EMT epithelial state | No matched wet-lab knockdown or drug-response data exist for these oral cells, so knockdown and drug (SMILES) predictions could not be scored; both arms are deferred to v1.1. The executed truth is a biopsy state difference, not an intervention. |
| Periodontitis perturbations | `IL1B`, `IL6`, `TNF`, `IFNG` cytokine perturbations | One free-text state perturbation: severe periodontitis microenvironment shift | Same reason: no per-cytokine ground truth in gingival tissue. |
| Stage 1 endpoint | Spearman rank and Recall@K against held-out wet-lab DEGs | (a) Token sign concordance against the biopsy change (53% OSCC, 51% periodontitis); (b) Recall@100 gene-selection enrichment against an expression-matched null, added at v1.0.0 (`scripts/compute_stage1_enrichment.py`; exported under the `stage1_gene_selection` key of `data/results/live_cellgemma_benchmark.json` and `data/results/workbench_payload.json`) | Wet-lab DEGs were replaced by the biopsy mean difference (target minus input), the only truth available for both cohorts. |
| Stage 2 endpoint | Pearson delta, MSE, MAE | Pearson delta (cell level, with cell-level bootstrap CI), Spearman, MSE, MAE, Top-100 DEG Pearson, donor-level Pearson for periodontitis | Added views; none removed. |
| Gate 1: MeanShiftBaseline | Model must beat `Delta_0` | Run as registered: 3 of 4 setups beat `Delta_0`; `parse` does not (`0.1343` versus `0.1868`) | None. |
| Gate 2: PermutedResidualNull | Permute residual shifts, `N = 100`, pass at `p < 0.05` | Run with `N = 100`, seed 42, on one cohort-centroid prediction per setup (the mean predicted change over that setup's cells): the model's own residual values (Stage 2 decoder output, centroid prediction minus the centroid `Delta_0`) are shuffled onto random genes with centroid expression above 0.1, without re-decoding; `p = 0.0099` in all 4 setups. It is therefore coupled to Stage 2, is not a donor-level test, and is not a decoder-free gene-selection test (Stage 1 enrichment, below, is) | The statistic is the gain in Pearson r over `Delta_0`. On `parse` the gain is negative, so passing there only means shuffled values hurt r more. |
| Gate 3: non-negativity | `predicted_expr >= 0` everywhere | Holds: `min_predicted_expr = 0.0` in all 4 setups | None. |
| Gate 4: biological directionality | OSCC reversal must raise `CDH1` relative to `SNAI2`, `LAMB3`, `VIM`, `SERPINE1`; periodontitis must recover canonical inflammatory direction | Not run as a pass/fail gate in the published run. Read post hoc from emitted tokens (`data/results/workbench_payload.json`): `CDH1` (true change `+5.181`) is called DOWN in 14 of 50 OSCC cells and UP in none; `SNAI2` (true `-4.366`) DOWN in 2, UP in none; `VIM` (true `-5.508`) never called. On this reading the gate fails for OSCC. Periodontitis direction is reported only as token concordance (51%) | Recorded here so the registered gate is answered rather than silently dropped. |
| Stage 1 serving | HTTPS completions at `router.huggingface.co`, `max_tokens = 1024` | Self-hosted OpenAI-compatible completions on a Modal A100 (`scripts/modal_cellgemma_server.py`), `bfloat16`, eager attention, `max_tokens = 256`, temperature 0 | The hosted router did not serve the model; the 256-token cap keeps about 128 signed tokens per cell (README limitation 5). Local laptop GPU stayed at 0 W, as registered. |
| Caching | SHA-256 prompt cache | As registered: 110 cached responses, `live_http_calls_made = 0` on the published rebuild | None. |

### 6.2 What these deviations change
1. **The executed study tests state transfer, not intervention prediction.** Neither cohort has a measured perturbation, so the benchmark asks whether CellGemma can move an input cell toward an observed disease or tumour state. This is a weaker claim than the registered knockdown and cytokine tests, and published text uses the narrower framing.
2. **Gate 4 fails on its registered OSCC markers.** That result is consistent with the published conclusion (Stage 1 direction near chance, Stage 2 amplitude 1.8x to 69.9x compressed) and does not change it.
3. **Unexecuted cohorts and perturbations are deferred to v1.1** (`GSE215403`, `GSE171213`, knockdown and SMILES drug arms). They are not claimed anywhere in v1.0.0.
