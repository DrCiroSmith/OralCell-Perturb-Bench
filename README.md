# OralCell-Perturb-Bench

I built `OralCell-Perturb-Bench` as a 100% cloud-API-first, model-agnostic benchmark for single-cell oral perturbation prediction. It pairs remote `CellGemma` completions (Stage 1) with a pure-NumPy CPU `ExpressionDecoder` (Stage 2) and mandatory null controls.

## Key Design Principles
1. **Zero Local GPU / Zero Large Downloads:** Stage 1 runs over remote HTTPS `/v1/completions` endpoints configured in `configs/models.yaml`. Stage 2 runs in pure NumPy on CPU in under 10 ms.
2. **Human Oral Cells Only:** Cohort loaders strip non-human and bacterial transcripts before gene ranking.
3. **Mandatory Null Controls:** Every model must beat `mean_shift_baseline` and pass `permuted_null_control` (`p = (k + 1) / (n + 1)` across `N = 100` perturbations).
4. **Deterministic SHA-256 Caching:** Identical remote prompts never pay twice.

## Quick Verification
```bash
.venv/bin/pytest -v
```

See [PROTOCOL.md](PROTOCOL.md) for pre-registered disproof gates and Stage 1 vs. Stage 2 OOD separation.
