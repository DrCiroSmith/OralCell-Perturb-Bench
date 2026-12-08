"""Stage 1 gene-selection enrichment: Mann-Whitney helper, provenance, and published-number parity."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

from oralcell_perturb.metrics import mann_whitney_u

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "data/results/live_cellgemma_benchmark.json"
PAYLOAD = ROOT / "data/results/workbench_payload.json"


def _s1() -> dict:
    return json.loads(LIVE.read_text(encoding="utf-8"))["stage1_gene_selection"]


def test_mann_whitney_separated_samples() -> None:
    r = mann_whitney_u([4, 5, 6], [1, 2, 3])
    assert r["u"] == 9.0 and r["auc"] == 1.0
    r = mann_whitney_u([1, 2, 3], [4, 5, 6])
    assert r["u"] == 0.0 and r["auc"] == 0.0


def test_mann_whitney_ties_count_half_and_symmetry() -> None:
    r = mann_whitney_u([1, 1], [1, 1])
    assert r["auc"] == 0.5 and r["p_two_sided"] == 1.0
    rng = np.random.default_rng(0)
    x, y = rng.normal(size=40), rng.normal(0.5, size=55)
    a, b = mann_whitney_u(x, y), mann_whitney_u(y, x)
    assert math.isclose(a["auc"] + b["auc"], 1.0)
    assert math.isclose(a["p_two_sided"], b["p_two_sided"])


def test_mann_whitney_matches_reference_value() -> None:
    # Hand derivation (no ties): n1 = 5, n2 = 3, U = 9, mean = 7.5, variance = 5 * 3 * 9 / 12 = 11.25,
    # z = 1.5 / sqrt(11.25) = 0.4472, two-sided normal p = erfc(z / sqrt(2)) = 0.6547.
    r = mann_whitney_u([1, 3, 5, 7, 9], [2, 4, 6])
    assert r["u"] == 9.0
    assert round(r["z"], 4) == 0.4472
    assert round(r["p_two_sided"], 4) == 0.6547


def test_mann_whitney_rejects_empty() -> None:
    with pytest.raises(ValueError):
        mann_whitney_u([], [1.0])


def test_stage1_provenance_matches_live_run() -> None:
    s1 = _s1()
    live = json.loads(LIVE.read_text(encoding="utf-8"))
    assert json.loads(PAYLOAD.read_text(encoding="utf-8"))["stage1_gene_selection"] == s1
    assert s1["source_run_id"] == live["run_id"]
    assert s1["source_dataset_sha256"] == live["dataset_sha256"]
    assert s1["live_http_calls"] == 0
    for c in s1["cohorts"].values():
        rc = c["recall_at_100"]
        n = s1["n_permutations"]
        assert math.isclose(rc["perm_p"], round((rc["null_at_or_above"] + 1) / (n + 1), 4))
        assert 0.0 <= rc["observed_mean"] <= 1.0
        mw = c["gene_level_mann_whitney"]
        assert not {"z", "p_two_sided"} & mw.keys(), "gene-level contrast must stay descriptive"
        assert "Descriptive only" in mw["note"]


def test_stage1_numbers_published() -> None:
    s1 = _s1()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    for c in s1["cohorts"].values():
        rc = c["recall_at_100"]
        for v in (f"{rc['observed_mean'] * 100:.1f}%", f"{rc['null_mean'] * 100:.1f}%", f"{rc['enrichment']:.1f}x"):
            assert v in readme and v in html


@pytest.mark.skipif(not (ROOT / ".cache/api_responses").is_dir() or not (ROOT / "data/cohorts").is_dir(),
                    reason="needs the local response cache and cohort matrices (not in git)")
def test_stage1_enrichment_is_reproducible_from_cache(tmp_path, monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location("s1", ROOT / "scripts/compute_stage1_enrichment.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    live, payload = tmp_path / "live.json", tmp_path / "payload.json"
    live.write_text(LIVE.read_text(encoding="utf-8"), encoding="utf-8")
    payload.write_text(PAYLOAD.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(mod, "RESULTS_PATH", live)
    monkeypatch.setattr(mod, "PAYLOAD_PATH", payload)
    monkeypatch.setattr("builtins.print", lambda *a, **k: None)
    assert mod.main() == 0
    assert live.read_text(encoding="utf-8") == LIVE.read_text(encoding="utf-8")
    assert payload.read_text(encoding="utf-8") == PAYLOAD.read_text(encoding="utf-8")
