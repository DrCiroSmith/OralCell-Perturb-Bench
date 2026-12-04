"""OralCell-Perturb-Bench: cloud-API-first single-cell oral perturbation benchmark."""

from oralcell_perturb.api_client import CompletionResult, RemoteCompletionsClient
from oralcell_perturb.baselines import (
    MeanShiftBaseline,
    PermutedNullControl,
    PermutedResidualNull,
)
from oralcell_perturb.cache import DiskResponseCache, compute_prompt_hash
from oralcell_perturb.config import BenchmarkConfig, load_config
from oralcell_perturb.decoder import ExpressionDecoder, soft_clamp_exp
from oralcell_perturb.metrics import (
    exact_permutation_pvalue,
    pearson_delta,
    recall_at_k,
    spearman_rank,
)
from oralcell_perturb.prompt import (
    PROMPT_INSTRUCTION,
    build_perturbation_prompt,
    is_human_gene_symbol,
    rank_top_genes,
    wrap_cellgemma_turn,
)

__all__ = [
    "BenchmarkConfig",
    "CompletionResult",
    "DiskResponseCache",
    "ExpressionDecoder",
    "MeanShiftBaseline",
    "PROMPT_INSTRUCTION",
    "PermutedNullControl",
    "PermutedResidualNull",
    "RemoteCompletionsClient",
    "build_perturbation_prompt",
    "compute_prompt_hash",
    "exact_permutation_pvalue",
    "is_human_gene_symbol",
    "load_config",
    "pearson_delta",
    "rank_top_genes",
    "recall_at_k",
    "soft_clamp_exp",
    "spearman_rank",
    "wrap_cellgemma_turn",
]
