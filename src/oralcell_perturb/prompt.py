"""Stage 1 CellGemma raw prompt builder, gene ranking, and human-only guardrail."""

from __future__ import annotations

import re
from typing import Mapping

PROMPT_INSTRUCTION = (
    "Examine how the single-cell sample, captured in 'Source:', responds"
    " transcriptionally to the perturbation under the stated experimental"
    " conditions. You are given the dataset-wide average prediction in 'Mean"
    " Global prediction:' and you need to predict the residual from that mean"
    " to the true final expression."
)

TURN_USER_OPEN = "<|turn>user\n"
TURN_CLOSE = "<turn|>\n"
TURN_MODEL_OPEN = "<|turn>model\n"
BOS_TOKEN = "<bos>"

# Guardrail #1: Exclude bacterial/microbial locus tags and non-human gene prefixes.
_NON_HUMAN_PATTERNS = (
    re.compile(r"^[A-Z]{2,5}_[0-9]{3,}$"),  # Bacterial locus tags e.g. PG_0123, FN_1042
    re.compile(r"^16S", re.IGNORECASE),
    re.compile(r"^23S", re.IGNORECASE),
    re.compile(r"^5S_", re.IGNORECASE),
    re.compile(r"^(?:BACT|MICRO|VIR|HSV|EBV|HPV)[_:-]", re.IGNORECASE),
)


def is_human_gene_symbol(symbol: str) -> bool:
    """Return True if the gene symbol passes the human-only oral cell guardrail."""
    cleaned = symbol.strip()
    if not cleaned:
        return False
    return not any(pattern.search(cleaned) for pattern in _NON_HUMAN_PATTERNS)


def rank_top_genes(
    expression: Mapping[str, float],
    top_k: int = 1000,
    include_zero: bool = False,
) -> list[str]:
    """Filter to human genes and rank descending by expression (tie-break: symbol ascending)."""
    if top_k <= 0:
        return []

    filtered: list[tuple[str, float]] = []
    for gene, val in expression.items():
        if not is_human_gene_symbol(gene):
            continue
        fval = float(val)
        if not include_zero and fval <= 0.0:
            continue
        filtered.append((gene.strip(), fval))

    filtered.sort(key=lambda item: (-item[1], item[0]))
    return [gene for gene, _ in filtered[:top_k]]


def wrap_cellgemma_turn(user_content: str) -> str:
    """Wrap user content in CellGemma's exact non-conversational turn template without double <bos>."""
    stripped = user_content
    while stripped.startswith(BOS_TOKEN):
        stripped = stripped[len(BOS_TOKEN) :]

    expected_prefix = f"{TURN_USER_OPEN}"
    expected_suffix = f"{TURN_CLOSE}{TURN_MODEL_OPEN}"
    if stripped.startswith(expected_prefix) and stripped.endswith(expected_suffix):
        return f"{BOS_TOKEN}{stripped}"

    return f"{BOS_TOKEN}{TURN_USER_OPEN}{stripped}{TURN_CLOSE}{TURN_MODEL_OPEN}"


def build_perturbation_prompt(
    expression: Mapping[str, float],
    perturbation_text: str,
    cell_context: str | None = None,
    kg_sentence: str | None = None,
    top_k: int = 1000,
) -> str:
    """Build the full Stage 1 CellGemma raw prompt for a single cell and perturbation."""
    ranked = rank_top_genes(expression, top_k=top_k)
    genes_block = " ".join(ranked)

    sections = [PROMPT_INSTRUCTION]
    if cell_context:
        sections.append(f"Cell context: {cell_context.strip()}")
    sections.append(f"Perturbation: {perturbation_text.strip()}")
    if kg_sentence:
        sections.append(f"Knowledge: {kg_sentence.strip()}")
    sections.append(f"Baseline genes (top {len(ranked)}): {genes_block}")

    body = "\n".join(sections)
    return wrap_cellgemma_turn(body)
