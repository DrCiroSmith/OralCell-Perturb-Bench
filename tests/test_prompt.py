"""Property and unit tests for Stage 1 CellGemma prompt formatting and human guardrail."""

from __future__ import annotations

from hypothesis import given, settings, strategies as st

from oralcell_perturb.prompt import (
    BOS_TOKEN,
    PROMPT_INSTRUCTION,
    TURN_CLOSE,
    TURN_MODEL_OPEN,
    TURN_USER_OPEN,
    build_perturbation_prompt,
    is_human_gene_symbol,
    rank_top_genes,
    wrap_cellgemma_turn,
)


@settings(max_examples=500, deadline=None)
@given(
    prefix_bos=st.sampled_from(["", "<bos>", "<bos><bos>"]),
    body=st.text(min_size=1, max_size=200),
)
def test_wrap_cellgemma_turn_no_double_bos(prefix_bos: str, body: str) -> None:
    wrapped = wrap_cellgemma_turn(f"{prefix_bos}{body}")
    assert wrapped.startswith(f"{BOS_TOKEN}{TURN_USER_OPEN}")
    assert wrapped.endswith(f"{TURN_CLOSE}{TURN_MODEL_OPEN}")
    assert not wrapped.startswith(f"{BOS_TOKEN}{BOS_TOKEN}")
    assert wrapped.count(BOS_TOKEN) == 1 or BOS_TOKEN in body


@settings(max_examples=500, deadline=None)
@given(
    n_genes=st.integers(min_value=1, max_value=1200),
    perturbation=st.text(
        alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_- "),
        min_size=1,
        max_size=40,
    ).filter(lambda s: s.strip() != ""),
)
def test_build_perturbation_prompt_top1000_and_instruction(
    n_genes: int,
    perturbation: str,
) -> None:
    expr = {f"GENE{i}": float(i + 1) for i in range(n_genes)}
    prompt = build_perturbation_prompt(expr, perturbation_text=perturbation, top_k=1000)

    assert prompt.startswith(f"{BOS_TOKEN}{TURN_USER_OPEN}")
    assert prompt.endswith(f"{TURN_CLOSE}{TURN_MODEL_OPEN}")
    assert not prompt.startswith(f"{BOS_TOKEN}{BOS_TOKEN}")
    assert PROMPT_INSTRUCTION in prompt
    expected_count = min(n_genes, 1000)
    assert f"Baseline genes (top {expected_count}):" in prompt
    if n_genes >= 1:
        assert f"GENE{n_genes - 1}" in prompt


def test_human_gene_guardrail_filters_bacterial_transcripts() -> None:
    expr = {
        "CDH1": 1.2,
        "LAMB3": 8.4,
        "SNAI2": 6.1,
        "PG_0123": 99.0,
        "FN_1042": 50.0,
        "16S_rRNA": 120.0,
        "BACT_TOXIN": 42.0,
    }
    assert is_human_gene_symbol("LAMB3")
    assert not is_human_gene_symbol("PG_0123")
    assert not is_human_gene_symbol("16S_rRNA")
    ranked = rank_top_genes(expr, top_k=1000)
    assert ranked == ["LAMB3", "SNAI2", "CDH1"]
