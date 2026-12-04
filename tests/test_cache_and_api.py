"""Property and unit tests for SHA-256 API cache idempotency, retries, and p-values."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given, settings, strategies as st
import httpx
import pytest

from oralcell_perturb.api_client import RemoteCompletionsClient
from oralcell_perturb.cache import DiskResponseCache, compute_prompt_hash
from oralcell_perturb.config import ModelEntry
from oralcell_perturb.metrics import exact_permutation_pvalue


@settings(max_examples=500, deadline=None)
@given(
    observed=st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    nulls=st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=150,
    ),
)
def test_exact_permutation_pvalue_property(observed: float, nulls: list[float]) -> None:
    p_val = exact_permutation_pvalue(observed, nulls)
    k = sum(1 for v in nulls if v >= observed)
    n = len(nulls)
    assert p_val == pytest.approx((k + 1) / (n + 1))
    assert 0.0 < p_val <= 1.0


@settings(max_examples=500, deadline=None)
@given(
    model_id=st.text(min_size=1, max_size=30),
    prompt=st.text(min_size=1, max_size=200),
    temp=st.floats(min_value=0.0, max_value=2.0, allow_nan=False, allow_infinity=False),
)
def test_sha256_prompt_hash_idempotent(model_id: str, prompt: str, temp: float) -> None:
    h1 = compute_prompt_hash(model_id, prompt, {"temperature": temp})
    h2 = compute_prompt_hash(model_id, prompt, {"temperature": temp})
    assert h1 == h2
    assert len(h1) == 64


def test_remote_client_cache_hit_and_retry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_HF_TOKEN", "dummy-test-token")
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(503, json={"error": "temporary unavailable"})
        return httpx.Response(200, json={"choices": [{"text": "CDH1 BASP1"}]})

    entry = ModelEntry(
        name="cellgemma_remote_api",
        kind="remote_completions",
        description="test",
        model_id="google/cellgemma-e4b",
        api_base="https://router.huggingface.co/v1",
        completions_path="/completions",
        api_key_env="TEST_HF_TOKEN",
        max_retries=2,
        backoff_base_seconds=0.0,
        generation={"temperature": 0.0, "max_tokens": 64},
    )
    cache = DiskResponseCache(tmp_path)
    client = RemoteCompletionsClient(
        model_entry=entry,
        cache=cache,
        transport=httpx.MockTransport(handler),
        sleep_fn=lambda _: None,
    )

    first = client.complete("<bos><|turn>user\ntest<turn|>\n<|turn>model\n")
    assert first.cached is False
    assert first.text == "CDH1 BASP1"
    assert call_count == 2  # 1 transient 503 + 1 success

    second = client.complete("<bos><|turn>user\ntest<turn|>\n<|turn>model\n")
    assert second.cached is True
    assert second.prompt_sha256 == first.prompt_sha256
    assert second.text == first.text
    assert call_count == 2  # Zero extra HTTP calls on cache hit


def test_forbids_local_ollama_11434() -> None:
    entry = ModelEntry(
        name="bad_local",
        kind="remote_completions",
        description="forbidden",
        model_id="google/cellgemma-e4b",
        api_base="http://127.0.0.1:11434/v1",
    )
    with pytest.raises(ValueError, match="Zero-watt guardrail"):
        RemoteCompletionsClient(entry)
