# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- Studio redesigned on the shared Castrellon Lab system: archival paper and confocal obsidian palette (emerald and carmine), Instrument Serif headings, Instrument Sans text, and JetBrains Mono data, on a hairline grid with registration reticles and tick rulers in place of rounded shadow cards.
- The first screen now carries the finding as the headline, three figures read from the results JSON, and the live virtual oral cell, with previous and next cell controls. The four verdicts sit in a hairline ledger below it; the five-step method, KPI figures, and facts move below the workbench.
- Labels are sentence case throughout, including the cell compartments.
- The page draws the virtual cell once, in the hero. Selecting a gene or compartment there shows a two-line readout under the cell, and an OSCC / Perio switch sits beside the cell controls. The workbench keeps the control rail, the full gene inspector, the beeswarm, and the Top-100 scatter. On phones the compartments are also available as a list.

### Added
- Fonts vendored as woff2 under `docs/vendor/fonts/` with their SIL Open Font License files; the page makes no font request to an external host.
- Ambient hero motion (membrane pulse and mRNA particle flow), a scroll-drawn overlay on the pipeline rail, and spring feedback on button presses. Each is a decorative overlay that tweens no data-bearing attribute, and none runs with `prefers-reduced-motion: reduce`, `?motion=off`, printing, or no Anime.js.
- `tests/test_vendor_offline.py`: checks that the four font sources are local woff2 files with OFL licenses and that no Google Fonts host is referenced.

## [1.0.2] - 2026-12-08

### Added
- Anime.js 5.0.1 (MIT) vendored at `docs/vendor/anime.min.js` with its license at `docs/vendor/anime.LICENSE.md`. The studio loads it from the repository, with no CDN request and no API or GPU call.
- Four studio motion sequences in `scripts/studio_template.html`: an mRNA droplet and Stage 1 token stream running the five-step pipeline rail on first view and on step selection; a signaling wave across the virtual oral cell (nucleus, keratins, junctions, MHC surface, invasive ECM) with called gene pills brightening at `stagger(14)` when the cell or disease changes; beeswarm marks gliding between decoders, rings closing on a selected cell, and Top-100 scatter points and amplitude bars revealed on scroll; and entrances for the 101-bar permutation strip, the parse baseline bars, the shrinkage bars, and the coin-flip bars.
- `tests/test_vendor_offline.py`: checks the vendored file's checksum, MIT header, and license file, that the studio loads it by relative path, and that the page has no external script source.

### Changed
- Every sequence tweens toward the geometry already written from the results JSON and then writes the exact attribute strings and labels back, so the settled page is identical to the static one. With `prefers-reduced-motion: reduce`, `?motion=off`, printing, or no script, nothing animates and the page renders its final state at once. In-page scrolling also drops smooth scrolling under those conditions.

## [1.0.1] - 2026-12-08

### Changed
- Studio hero cards now follow the three README questions: MODEL GENE CHOICE: THIN, MODEL SIGN: COIN FLIP, and MODEL EFFECT SIZE: FAILS. The permutation result is stated as a narrow gene-placement check with no pass tag, and two metric cards drop their test numbers.

### Fixed
- `PROTOCOL.md` section 6.1 pointed to a results file that does not exist; it now names the `stage1_gene_selection` key in the two results files.

### Removed
- The z score and p-value of the gene-level Mann-Whitney contrast from the exported results. Genes are co-regulated and not independent, so the AUC and medians are reported as descriptive only.

## [1.0.0] - 2026-12-08

### Added
- `LICENSE` (MIT), `CITATION.cff` (with the `GSE103322` and `GSE164241` source papers), and this changelog.
- Stage 1 gene-selection enrichment (`scripts/compute_stage1_enrichment.py`), computed from the 110 cached CellGemma responses with zero API, GPU, or network calls. It scores Recall@100 per cell with `recall_at_k` (the Stage 1 metric registered in `PROTOCOL.md` section 3) against an expression-matched null (1,000 draws, seed 42), plus the mean absolute true change of selected genes and a gene-level Mann-Whitney contrast. Results are exported additively under `stage1_gene_selection` in both `data/results/live_cellgemma_benchmark.json` and `data/results/workbench_payload.json`.
- Pure-NumPy `mann_whitney_u` (tie-corrected normal approximation) in `oralcell_perturb.metrics`, with tests.
- `PROTOCOL.md` section 6: a Pre-Registration versus Executed Scope table and deviation log covering cohorts, perturbations, endpoints, all four disproof gates (including a post hoc reading of the OSCC directionality gate), and serving. `GSE215403`, `GSE171213`, and the knockdown and SMILES drug arms are deferred to v1.1.
- The Modal A100 completions server and live benchmark runner that produced the cached responses (`scripts/modal_cellgemma_server.py`, `scripts/run_live_cellgemma_benchmark.py`).
- Executive callout on the README and studio separating the working benchmark harness from the falsified zero-shot model, and a three-row table scoring gene selection, sign, and amplitude separately.
- Mobile compartment list under the studio cell map.

### Changed
- The permutation test (`p = 0.0099`) is now described everywhere as one cohort-centroid test per setup, built from Stage 2 decoder output, and not a donor-level or decoder-free test.
- Studio verdict tags read MODEL TEST 1, MODEL TEST 2, and MODEL GENE CHOICE.
- Studio colours meet WCAG AA 4.5:1 for text in light and dark themes.
- At 620 px and below the cell map fits the viewport instead of a 1,000 px pan.
- Package version set to 1.0.0 with an MIT license field.

### Removed
- Tracked `src/oralcell_perturb_bench.egg-info/` build metadata (now ignored).

## [0.1.0] - 2026-12-05

### Added
- Cloud-API-first benchmark scaffold, pre-registered protocol, cohort loaders for `GSE103322` and `GSE164241`, pure-NumPy `ExpressionDecoder`, `MeanShiftBaseline` and `PermutedResidualNull`, SHA-256 response cache, live CellGemma E4B run (`run_id = d800bf55-da91-48d6-94c2-c9c82b1395a5`), README figures, and the interactive studio on GitHub Pages.
