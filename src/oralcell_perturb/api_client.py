"""Remote HTTPS /v1/completions client with retry/backoff and SHA-256 disk caching."""

from __future__ import annotations

from dataclasses import dataclass
import os
import random
import re
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

import httpx

from oralcell_perturb.cache import DiskResponseCache, compute_prompt_hash
from oralcell_perturb.config import ModelEntry

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class CompletionResult:
    text: str
    model_id: str
    prompt_sha256: str
    cached: bool
    raw_response: dict[str, Any]


def _expand_env_placeholders(template: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        var_name = match.group(1)
        value = os.environ.get(var_name)
        if not value:
            raise EnvironmentError(f"Missing required environment variable: {var_name}")
        return value

    return _ENV_PATTERN.sub(_replace, template)


def _assert_not_local_ollama(api_base: str) -> None:
    parsed = urlparse(api_base)
    host = (parsed.hostname or "").lower()
    if parsed.port == 11434 and host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
        raise ValueError(
            "Zero-watt guardrail violation: local Ollama (:11434) is strictly forbidden."
        )


def _extract_completion_text(payload: Mapping[str, Any]) -> str:
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, Mapping):
            if "text" in first and isinstance(first["text"], str):
                return first["text"]
            message = first.get("message")
            if isinstance(message, Mapping) and isinstance(message.get("content"), str):
                return message["content"]
    predictions = payload.get("predictions")
    if isinstance(predictions, list) and predictions:
        return str(predictions[0])
    if isinstance(payload.get("generated_text"), str):
        return payload["generated_text"]
    raise ValueError("Unable to extract completion text from remote API response.")


class RemoteCompletionsClient:
    """Cloud-API-first raw /v1/completions client for Stage 1 CellGemma inference."""

    def __init__(
        self,
        model_entry: ModelEntry,
        cache: DiskResponseCache | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if not model_entry.api_base or not model_entry.model_id:
            raise ValueError("ModelEntry must define api_base and model_id.")
        _assert_not_local_ollama(model_entry.api_base)

        self.model_entry = model_entry
        self.cache = cache
        self.transport = transport
        self.sleep_fn = sleep_fn

    def _build_url(self) -> str:
        base = self.model_entry.api_base.rstrip("/")
        path = _expand_env_placeholders(self.model_entry.completions_path)
        if not path.startswith("/"):
            path = f"/{path}"
        return f"{base}{path}"

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.model_entry.api_key_env:
            token = os.environ.get(self.model_entry.api_key_env)
            if token:
                headers["Authorization"] = f"Bearer {token}"
        return headers

    def complete(self, raw_prompt: str) -> CompletionResult:
        """Execute Stage 1 raw prompt completion with SHA-256 disk cache and retries."""
        model_id = str(self.model_entry.model_id)
        gen = dict(self.model_entry.generation)
        prompt_hash = compute_prompt_hash(model_id, raw_prompt, gen)

        if self.cache is not None:
            cached_record = self.cache.get(prompt_hash)
            if cached_record is not None:
                resp_payload = cached_record["response"]
                return CompletionResult(
                    text=_extract_completion_text(resp_payload),
                    model_id=model_id,
                    prompt_sha256=prompt_hash,
                    cached=True,
                    raw_response=resp_payload,
                )

        url = self._build_url()
        headers = self._build_headers()
        body: dict[str, Any] = {
            "model": model_id,
            "prompt": raw_prompt,
            **gen,
        }

        last_error: Exception | None = None
        max_attempts = max(1, self.model_entry.max_retries + 1)

        with httpx.Client(
            timeout=self.model_entry.timeout_seconds,
            transport=self.transport,
        ) as client:
            for attempt in range(max_attempts):
                try:
                    response = client.post(url, headers=headers, json=body)
                    if response.status_code in _RETRYABLE_STATUS_CODES:
                        raise httpx.HTTPStatusError(
                            f"Retryable HTTP {response.status_code}",
                            request=response.request,
                            response=response,
                        )
                    response.raise_for_status()
                    payload = response.json()
                    if self.cache is not None:
                        self.cache.set(prompt_hash, model_id, raw_prompt, payload)
                    return CompletionResult(
                        text=_extract_completion_text(payload),
                        model_id=model_id,
                        prompt_sha256=prompt_hash,
                        cached=False,
                        raw_response=payload,
                    )
                except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                    last_error = exc
                    if isinstance(exc, httpx.HTTPStatusError):
                        if exc.response.status_code not in _RETRYABLE_STATUS_CODES:
                            raise
                    if attempt + 1 >= max_attempts:
                        break
                    delay = self.model_entry.backoff_base_seconds * (2**attempt)
                    jitter = random.uniform(0.0, 0.25 * delay)
                    self.sleep_fn(delay + jitter)

        assert last_error is not None
        raise last_error
