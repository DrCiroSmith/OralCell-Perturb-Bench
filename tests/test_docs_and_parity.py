"""Verify JSON-to-SVG/README/HTML numeric parity and editorial hygiene."""

from __future__ import annotations

import json
from pathlib import Path
import re


def test_docs_and_svgs_hygiene() -> None:
    files = [
        Path("README.md"),
        Path("docs/index.html"),
        Path("assets/hero_banner_light.svg"),
        Path("assets/hero_banner_dark.svg"),
        Path("assets/fig1_cohort_vs_null_light.svg"),
        Path("assets/fig1_cohort_vs_null_dark.svg"),
        Path("assets/fig2_stage1_stage2_architecture_light.svg"),
        Path("assets/fig2_stage1_stage2_architecture_dark.svg"),
    ]
    for p in files:
        assert p.exists(), f"Missing {p}"
        txt = p.read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"Em-dash found in {p}"
        assert "\u2013" not in txt, f"En-dash found in {p}"
        if p.suffix in (".md", ".html"):
            assert not re.search(r"\b(we|our|us)\b", txt, flags=re.IGNORECASE), f"Forbidden pronoun in {p}"


def test_numeric_parity_with_results_json() -> None:
    data = json.loads(Path("data/results/live_cellgemma_benchmark.json").read_text(encoding="utf-8"))
    readme = Path("README.md").read_text(encoding="utf-8")
    html = Path("docs/index.html").read_text(encoding="utf-8")
    svg = Path("assets/fig1_cohort_vs_null_light.svg").read_text(encoding="utf-8")

    for key, r in data["results"].items():
        cg = f"{r['cellgemma_pearson_mean']:.4f}"
        d0 = f"{r['delta_0_pearson_mean']:.4f}"
        assert cg in readme, f"Missing {cg} for {key} in README.md"
        assert d0 in readme, f"Missing {d0} for {key} in README.md"
        assert cg in html, f"Missing {cg} for {key} in docs/index.html"
        assert d0 in html, f"Missing {d0} for {key} in docs/index.html"
        assert cg in svg, f"Missing {cg} for {key} in fig1 SVG"
