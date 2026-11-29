"""Offline Qwen inference on Apple Silicon or the Transformers runtime."""

import os
from pathlib import Path


class MLXBackend:
    def __init__(self, path):
        import mlx.core as mx
        from mlx_vlm import load

        self.model, self.processor = load(str(path))
        if os.environ.get("QWEN_NORM"):
            self.model.language_model.model.norm.weight = mx.load(
                os.environ["QWEN_NORM"]
            )["weight"]
        self.ids = [
            self.processor.tokenizer.encode(chr(65 + i), add_special_tokens=False)[0]
            for i in range(16)
        ]

    def index(self, prompt, board, n):
        import mlx.core as mx
        from mlx_vlm.prompt_utils import apply_chat_template
        from mlx_vlm.utils import prepare_inputs

        msg = apply_chat_template(
            self.processor, self.model.config, prompt, num_images=1
        )
        inputs = dict(
            prepare_inputs(
                self.processor,
                images=[board],
                prompts=msg,
                image_token_index=self.model.config.image_token_id,
            )
        )
        if "attention_mask" in inputs:
            inputs["mask"] = inputs.pop("attention_mask")
        logits = self.model(**inputs, logits_to_keep=1).logits[
            0, -1, mx.array(self.ids[:n])
        ]
        return int(mx.argmax(logits).item())


class TorchBackend:
    def __init__(self, path):
        import torch
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

        self.device = os.environ.get("QWEN_DEVICE") or (
            "cuda" if torch.cuda.is_available() else "cpu"
        )
        self.processor = AutoProcessor.from_pretrained(path, local_files_only=True)
        self.model = (
            Qwen3VLForConditionalGeneration.from_pretrained(
                path, local_files_only=True, dtype=torch.bfloat16
            )
            .eval()
            .to(self.device)
        )
        self.ids = [
            self.processor.tokenizer.encode(chr(65 + i), add_special_tokens=False)[0]
            for i in range(16)
        ]

    def index(self, prompt, board, n):
        import torch

        messages = [
            {
                "role": "user",
                "content": [{"type": "image"}, {"type": "text", "text": prompt}],
            }
        ]
        text = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.processor(text=[text], images=[board], return_tensors="pt").to(
            self.device
        )
        with torch.inference_mode():
            logits = self.model(**inputs, logits_to_keep=1).logits[0, -1, self.ids[:n]]
        return int(logits.argmax().item())


def backend():
    path = Path(
        os.environ.get("QWEN_MODEL")
        or Path(os.environ.get("RC_WEIGHTS_DIR", "/weights")) / "qwen"
    )
    return (
        MLXBackend(path)
        if os.environ.get("QWEN_BACKEND") == "mlx"
        else TorchBackend(path)
    )
