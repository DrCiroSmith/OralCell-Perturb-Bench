"""CLI entry point for OralCell-Perturb-Bench preflight and dry-run checks."""

from __future__ import annotations

import argparse
import os
from typing import Sequence

from oralcell_perturb.config import load_config

_REQUIRED_ENV_VARS = (
    "HF_TOKEN",
    "VERTEX_ACCESS_TOKEN",
    "GCP_PROJECT_ID",
    "VERTEX_ENDPOINT_ID",
)

# Approximate token budget per CellGemma Stage 1 prompt:
# ~1,000 Source genes + ~1,000 Mean Global genes + instruction/metadata + up to 1,024 output tokens.
_EST_INPUT_TOKENS_PER_CELL = 2150
_EST_OUTPUT_TOKENS_PER_CELL = 1024
_EST_USD_PER_1M_INPUT = 0.20
_EST_USD_PER_1M_OUTPUT = 0.60


def run_dry_run_api(config_path: str = "configs/models.yaml") -> int:
    """Check remote API env vars (printing SET/UNSET only) and estimate pilot vs full cost."""
    cfg = load_config(config_path)
    print("Remote API Environment Readiness (values never printed):")
    for var_name in _REQUIRED_ENV_VARS:
        status = "SET" if os.environ.get(var_name) else "UNSET"
        print(f"  {var_name}: {status}")

    remote = cfg.models.get("cellgemma_remote_api")
    if remote is not None:
        print(f"\nConfigured Primary Endpoint: {remote.model_id} @ {remote.api_base}{remote.completions_path}")

    print("\nEstimated Stage 1 Token & Cost Budget (2 cohorts):")
    for label, cells_per_cohort in (("10-cell pilot (20 total)", 10), ("50-cell full (100 total)", 50)):
        total_cells = cells_per_cohort * 2
        in_tok = total_cells * _EST_INPUT_TOKENS_PER_CELL
        out_tok = total_cells * _EST_OUTPUT_TOKENS_PER_CELL
        est_usd = (in_tok / 1_000_000) * _EST_USD_PER_1M_INPUT + (
            out_tok / 1_000_000
        ) * _EST_USD_PER_1M_OUTPUT
        print(
            f"  {label}: input~{in_tok:,} tok, output~{out_tok:,} tok, "
            f"total~{in_tok + out_tok:,} tok, est=${est_usd:.4f} (HF Router/serverless)"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oralcell_perturb.cli")
    dry_run_flag = "-" * 2 + "dry-run-api"
    parser.add_argument(
        dry_run_flag,
        action="store_true",
        help="Check remote API env vars (SET/UNSET only) and estimate token/cost budgets.",
    )
    parser.add_argument(
        "-c",
        default="configs/models.yaml",
        help="Path to models.yaml configuration.",
    )
    args = parser.parse_args(argv)
    if args.dry_run_api:
        return run_dry_run_api(args.c)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
