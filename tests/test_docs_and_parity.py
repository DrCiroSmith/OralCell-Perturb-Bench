"""Verify JSON-to-SVG/README/HTML numeric parity, build reproducibility, and editorial hygiene."""

from __future__ import annotations

import importlib.util
import json
from html.parser import HTMLParser
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parent.parent
PUBLISHED = [
    Path("README.md"),
    Path("docs/index.html"),
    Path("assets/hero_banner_light.svg"),
    Path("assets/hero_banner_dark.svg"),
    Path("assets/fig1_cohort_vs_null_light.svg"),
    Path("assets/fig1_cohort_vs_null_dark.svg"),
    Path("assets/fig2_stage1_stage2_architecture_light.svg"),
    Path("assets/fig2_stage1_stage2_architecture_dark.svg"),
]
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")


def _read(p: Path) -> str:
    return (ROOT / p).read_text(encoding="utf-8")


def _results() -> dict:
    return json.loads(_read(Path("data/results/live_cellgemma_benchmark.json")))


def _payload() -> dict:
    return json.loads(_read(Path("data/results/workbench_payload.json")))


class _ProseExtractor(HTMLParser):
    """Collect human-visible text, skipping <style>/<script> blocks and comments."""

    def __init__(self) -> None:
        super().__init__()
        self.skip = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in ("style", "script"):
            self.skip += 1

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in ("style", "script"):
            self.skip -= 1

    def handle_data(self, data):  # noqa: ANN001
        if not self.skip:
            self.chunks.append(data)


def _prose(p: Path) -> str:
    txt = _read(p)
    if p.suffix == ".md":
        txt = re.sub(r"<!--.*?-->", "", txt, flags=re.S)
        txt = re.sub(r"```.*?```", "", txt, flags=re.S)
        # Markdown table alignment rows (| :--- | ---: |) are syntax, not prose.
        return "\n".join(ln for ln in txt.splitlines() if not re.fullmatch(r"\s*\|[\s:|-]+\|\s*", ln))
    ex = _ProseExtractor()
    ex.feed(txt)
    return "\n".join(ex.chunks)


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_docs_and_site", ROOT / "scripts/build_docs_and_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("p", PUBLISHED, ids=str)
def test_no_em_or_en_dashes(p: Path) -> None:
    txt = _read(p)
    assert "—" not in txt, f"Em-dash found in {p}"
    assert "–" not in txt, f"En-dash found in {p}"


@pytest.mark.parametrize("p", PUBLISHED, ids=str)
def test_no_emojis(p: Path) -> None:
    hit = EMOJI.search(_read(p))
    assert hit is None, f"Emoji {hit.group(0)!r} found in {p}"


@pytest.mark.parametrize("p", PUBLISHED, ids=str)
def test_no_prose_double_hyphens(p: Path) -> None:
    prose = _prose(p)
    assert "--" not in prose, f"Prose double-hyphen found in {p}"


@pytest.mark.parametrize("p", PUBLISHED, ids=str)
def test_solo_authorship_pronouns(p: Path) -> None:
    hit = re.search(r"\b(we|our|us|ours)\b", _read(p), flags=re.IGNORECASE)
    assert hit is None, f"Forbidden pronoun {hit.group(0)!r} in {p}"


def test_numeric_parity_with_results_json() -> None:
    data = _results()
    readme = _read(Path("README.md"))
    html = _read(Path("docs/index.html"))
    svg = _read(Path("assets/fig1_cohort_vs_null_light.svg"))
    for key, r in data["results"].items():
        cg = f"{r['cellgemma_pearson_mean']:.4f}"
        d0 = f"{r['delta_0_pearson_mean']:.4f}"
        lo, hi = (f"{v:.4f}" for v in r["cellgemma_pearson_ci95"])
        for name, txt in (("README.md", readme), ("docs/index.html", html)):
            for v in (cg, d0, lo, hi):
                assert v in txt, f"Missing {v} for {key} in {name}"
        assert cg in svg and d0 in svg, f"Missing {key} values in fig1 SVG"


def test_headline_claims_match_json() -> None:
    data = _results()
    res = data["results"]
    html = _read(Path("docs/index.html"))
    perm = {f"{r['residual_perm_p_value']:.4f}" for r in res.values()}
    assert perm == {"0.0099"}
    assert "p = 0.0099" in html
    parse = res["periodontitis_immune/parse"]
    assert parse["beats_delta_0_pearson"] is False
    assert f"{parse['cellgemma_pearson_mean']:.4f} <small>vs</small> {parse['delta_0_pearson_mean']:.4f}" in html
    assert f"{data['api_stats']['total_tokens']:,}" in html
    assert data["api_stats"]["live_http_calls_made"] == 0


def test_amplitude_kpi_is_computed_not_asserted() -> None:
    amp = _payload()["amplitude"]["oscc_pemt/tahoe"]
    ratio = amp["true_abs_max"] / amp["cg_abs_max"]
    html = _read(Path("docs/index.html"))
    assert f"{ratio:.1f}x" in html
    assert f"{amp['true_abs_max']:.2f}" in html


def test_per_cell_concordance_sums_and_gate4_landmarks() -> None:
    p = _payload()
    for coh in ("oscc", "perio"):
        cells = p["cells"][coh]
        assert sum(c["conc_ok"] for c in cells) == p["concordance"][coh]["concordant"]
        assert sum(c["conc_tot"] for c in cells) == p["concordance"][coh]["tokens"]
        assert sum(c["conc_zero_truth"] for c in cells) == p["concordance"][coh]["zero_truth_tokens"]
        assert all(c["conc_tot"] > 0 for c in cells)
    for g in ("CDH1", "LAMB3", "SNAI2", "VIM", "SERPINE1"):
        assert g in p["truth"]["oscc"]


def test_donor_breakdown_matches_cells() -> None:
    p = _payload()
    cells = p["cells"]["perio"]
    for key, rows in p["donor_breakdown"].items():
        dec = key.split("/")[1]
        for row in rows:
            vals = [c["r_by_dec"][dec]["cg"] for c in cells if c["donor"] == row["donor"]]
            assert vals == row["cg_values"]
            assert len(vals) == row["n_cells"] == 20
            assert abs(sum(vals) / len(vals) - row["cg_mean"]) < 1e-3


def test_built_outputs_are_reproducible_from_json() -> None:
    b = _load_builder()
    data, payload = _results(), _payload()
    d = b.compute_derived(data, payload)
    assert b.build_html(data, payload, d) == _read(Path("docs/index.html"))
    assert b.build_readme(data, payload, d) == _read(Path("README.md"))
    for theme in ("light", "dark"):
        assert b.build_fig1_svg(data, d, theme) == _read(Path(f"assets/fig1_cohort_vs_null_{theme}.svg"))
        assert b.build_hero_svg(data, d, theme) == _read(Path(f"assets/hero_banner_{theme}.svg"))
        assert b.build_fig2_svg(data, d, theme) == _read(Path(f"assets/fig2_stage1_stage2_architecture_{theme}.svg"))
