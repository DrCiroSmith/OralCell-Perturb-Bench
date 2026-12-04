"""Human-only oral single-cell cohorts (OSCC p-EMT and Periodontitis Immune)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from oralcell_perturb.prompt import is_human_gene_symbol


@dataclass(frozen=True)
class PerturbationTarget:
    name: str
    modality: str  # "genetic_kd", "small_molecule", "cytokine"
    identifier: str  # HGNC symbol or SMILES


@dataclass(frozen=True)
class CohortSpec:
    cohort_id: str
    title: str
    geo_accessions: tuple[str, ...]
    matched_decoders: tuple[str, ...]
    targets: tuple[PerturbationTarget, ...]


@dataclass(frozen=True)
class OralCellSample:
    cell_id: str
    cohort_id: str
    accession: str
    expression: dict[str, float]
    perturbation: PerturbationTarget


OSCC_PEMT_COHORT = CohortSpec(
    cohort_id="oscc_pemt",
    title="Human HPV-negative OSCC Malignant Partial-EMT Reversal",
    geo_accessions=("GSE103322", "GSE215403"),
    matched_decoders=("tahoe", "sciplex"),
    targets=(
        PerturbationTarget("EZH2_KD", "genetic_kd", "EZH2"),
        PerturbationTarget("SNAI2_KD", "genetic_kd", "SNAI2"),
        PerturbationTarget("BASP1_KD", "genetic_kd", "BASP1"),
        PerturbationTarget("SERPINE1_KD", "genetic_kd", "SERPINE1"),
        PerturbationTarget("TGFBR1_KD", "genetic_kd", "TGFBR1"),
        PerturbationTarget(
            "Tazemetostat",
            "small_molecule",
            "CCN(C1CCOCC1)c1cc(NC(=O)c2c(C)cc(CN3CCOCC3)cc2)cc(-c2ccc(C(=O)N3CCOCC3)cc2)c1C",
        ),
        PerturbationTarget(
            "Galunisertib",
            "small_molecule",
            "Cc1cccc(-c2n[nH]c3c2-c2nc4cccc(C(N)=O)c4n2CC3)n1",
        ),
        PerturbationTarget(
            "Panobinostat",
            "small_molecule",
            "Cc1c(CCNCC=Cc2ccc(C(=O)NO)cc2)[nH]c2ccccc12",
        ),
    ),
)

PERIODONTITIS_IMMUNE_COHORT = CohortSpec(
    cohort_id="periodontitis_immune",
    title="Human Gingival Leukocytes in Health vs. Severe Periodontitis",
    geo_accessions=("GSE164241", "GSE171213"),
    matched_decoders=("parse", "dong"),
    targets=(
        PerturbationTarget("IL1B", "cytokine", "IL1B"),
        PerturbationTarget("IL6", "cytokine", "IL6"),
        PerturbationTarget("TNF", "cytokine", "TNF"),
        PerturbationTarget("IFNG", "cytokine", "IFNG"),
    ),
)

COHORT_REGISTRY: dict[str, CohortSpec] = {
    OSCC_PEMT_COHORT.cohort_id: OSCC_PEMT_COHORT,
    PERIODONTITIS_IMMUNE_COHORT.cohort_id: PERIODONTITIS_IMMUNE_COHORT,
}


def sanitize_human_expression(expression: Mapping[str, float]) -> dict[str, float]:
    """Guardrail #1: Strip all non-human and bacterial transcripts."""
    cleaned: dict[str, float] = {}
    for symbol, value in expression.items():
        if is_human_gene_symbol(symbol):
            cleaned[symbol.strip()] = max(0.0, float(value))
    return cleaned


def is_pemt_high_cell(expression: Mapping[str, float]) -> bool:
    """Check canonical OSCC p-EMT signature (LAMB3/SNAI2/VIM/SERPINE1 high, CDH1 low)."""
    pemt_markers = ("LAMB3", "SNAI2", "VIM", "SERPINE1")
    pemt_mean = sum(float(expression.get(g, 0.0)) for g in pemt_markers) / len(pemt_markers)
    cdh1 = float(expression.get("CDH1", 0.0))
    return pemt_mean > cdh1


def build_cohort_samples(
    cohort_id: str,
    records: Iterable[tuple[str, str, Mapping[str, float], PerturbationTarget]],
) -> list[OralCellSample]:
    """Construct sanitized human-only OralCellSample records for a registered cohort."""
    if cohort_id not in COHORT_REGISTRY:
        raise KeyError(f"Unknown cohort_id: {cohort_id}")

    samples: list[OralCellSample] = []
    for cell_id, accession, raw_expr, target in records:
        samples.append(
            OralCellSample(
                cell_id=cell_id,
                cohort_id=cohort_id,
                accession=accession,
                expression=sanitize_human_expression(raw_expr),
                perturbation=target,
            )
        )
    return samples
