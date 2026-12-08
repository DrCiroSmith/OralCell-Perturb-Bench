"""Ephemeral Modal A100 OpenAI-compatible /v1/completions server for google/cellgemma-e4b."""

import os
import time
import uuid
from typing import Any

import modal

APP_NAME = "oralcell-cellgemma"
MODEL_ID = "google/cellgemma-e4b"
HF_CACHE_DIR = "/root/.cache/huggingface"

app = modal.App(APP_NAME)
hf_volume = modal.Volume.from_name("cellgemma-hf-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch",
        "accelerate",
        "transformers>=5.15.0",
        "fastapi[standard]",
        "uvicorn",
        "safetensors",
    )
    .env({"HF_HOME": HF_CACHE_DIR})
)


@app.cls(
    image=image,
    gpu="A100",
    min_containers=0,
    max_containers=4,
    scaledown_window=60,
    volumes={HF_CACHE_DIR: hf_volume},
    timeout=600,
)
@modal.concurrent(max_inputs=1)
class CellGemmaServer:
    @modal.enter()
    def load_model(self) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
        try:
            self.model = AutoModelForCausalLM.from_pretrained(
                MODEL_ID,
                torch_dtype=torch.bfloat16,
                attn_implementation="sdpa",
            ).to("cuda:0")
            self.attn_impl = "sdpa"
        except Exception:
            self.model = AutoModelForCausalLM.from_pretrained(
                MODEL_ID,
                torch_dtype=torch.bfloat16,
                attn_implementation="eager",
            ).to("cuda:0")
            self.attn_impl = "eager"
        self.model.eval()

    @modal.asgi_app()
    def web_app(self) -> Any:
        from fastapi import FastAPI, Request
        import torch

        api = FastAPI(title="CellGemma E4B OpenAI-Compatible Server")

        @api.get("/v1/models")
        def list_models() -> dict[str, Any]:
            return {
                "object": "list",
                "data": [
                    {
                        "id": MODEL_ID,
                        "object": "model",
                        "owned_by": "google",
                        "attn_implementation": self.attn_impl,
                    }
                ],
            }

        @api.post("/v1/completions")
        async def completions(request: Request) -> dict[str, Any]:
            req = await request.json()
            prompt = str(req["prompt"])
            model_name = str(req.get("model", MODEL_ID))
            max_tokens = int(req.get("max_tokens", 1024))
            temperature = float(req.get("temperature", 0.0))
            top_p = float(req.get("top_p", 1.0))
            stop = req.get("stop")

            inputs = self.tokenizer(prompt, return_tensors="pt").to("cuda:0")
            prompt_tokens = int(inputs["input_ids"].shape[1])

            do_sample = temperature > 0.0
            gen_kwargs: dict[str, Any] = {
                "max_new_tokens": max_tokens,
                "do_sample": do_sample,
                "pad_token_id": self.tokenizer.eos_token_id,
            }
            if do_sample:
                gen_kwargs["temperature"] = temperature
                gen_kwargs["top_p"] = top_p

            with torch.inference_mode():
                output_ids = self.model.generate(**inputs, **gen_kwargs)

            new_ids = output_ids[0, prompt_tokens:]
            completion_tokens = int(new_ids.shape[0])
            text = self.tokenizer.decode(new_ids, skip_special_tokens=False)

            if stop:
                for stop_seq in stop:
                    if stop_seq and stop_seq in text:
                        text = text.split(stop_seq, 1)[0]

            return {
                "id": f"cmpl-{uuid.uuid4().hex[:12]}",
                "object": "text_completion",
                "created": int(time.time()),
                "model": model_name,
                "choices": [
                    {
                        "text": text,
                        "index": 0,
                        "logprobs": None,
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            }

        return api
