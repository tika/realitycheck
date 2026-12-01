"""Three RGB-only, four-by-four pointing decisions using Qwen's native next-token logits."""

import os
from pathlib import Path
import string

import mlx.core as mx
import mlx.nn as nn
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from mlx_vlm import load
from mlx_vlm.prompt_utils import apply_chat_template
from mlx_vlm.utils import prepare_inputs

LETTERS = string.ascii_uppercase[:16]
FULL = (0, 0, 640, 360)
TARGET = {
    "bolt": "the loose metal bolt shaft",
    "washer": "the loose circular washer",
    "small_bolt": "the smaller, slimmer of the two loose bolts, on its shaft",
    "nut": "the large loose hexagonal nut",
}
REV = "9c4f5209e57b31f4b9dfba735de3fb983739c9cc"
DEFAULT_MODEL = (
    Path.home()
    / ".cache/huggingface/hub/models--mlx-community--Qwen3-VL-2B-Instruct-4bit/snapshots"
    / REV
)


def subcell(box, index):
    x, y, X, Y = box
    col, row = index % 4, index // 4
    return (
        x + (X - x) * col // 4,
        y + (Y - y) * row // 4,
        x + (X - x) * (col + 1) // 4,
        y + (Y - y) * (row + 1) // 4,
    )


def contains(box, point):
    x, y, X, Y = box
    return x <= point[0] < X and y <= point[1] < Y


def grid(image, box):
    im = image.crop(box).resize((448, 256), Image.Resampling.BILINEAR)
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=13)
    for i, letter in enumerate(LETTERS):
        x, y, X, Y = subcell((0, 0, *im.size), i)
        draw.rectangle((x, y, X - 1, Y - 1), outline="#b0a68c")
        draw.rectangle((x + 1, y + 1, x + 14, y + 16), fill="#202326")
        draw.text((x + 3, y + 1), letter, fill="white", font=font)
    return im


class CaptureNorm(nn.Module):
    def __init__(self, norm):
        super().__init__()
        self.norm = norm

    def __call__(self, x):
        out = self.norm(x)
        object.__setattr__(self, "last", out[0, -1, :])
        return out


class Qwen:
    def __init__(self):
        model_path = os.getenv("QWEN_MODEL", str(DEFAULT_MODEL))
        self.model, self.processor = load(model_path)
        language = self.model.language_model.model
        self.tap = CaptureNorm(language.norm)
        language.norm = self.tap
        self.initial = self.tap.norm.weight
        token = self.processor.tokenizer
        ids = [token.encode(c, add_special_tokens=False) for c in LETTERS]
        assert all(len(x) == 1 for x in ids)
        self.ids = mx.array([x[0] for x in ids])
        self.letter_weights = np.array(
            language.embed_tokens(self.ids).astype(mx.float32)
        )
        self.prompts = {}
        for part, description in TARGET.items():
            text = f"Locate the center of {description}. Which grid cell contains the target center? The image has 16 cells labeled A through P by rows. Answer with exactly one uppercase letter."
            self.prompts[part] = apply_chat_template(
                self.processor, self.model.config, text, num_images=1
            )

    def scale(self, delta):
        self.tap.norm.weight = (self.initial * (1 + mx.array(delta))).astype(
            self.initial.dtype
        )
        mx.eval(self.tap.norm.weight)

    def forward(self, im, box, part):
        inputs = prepare_inputs(
            self.processor,
            images=[grid(im, box)],
            prompts=self.prompts[part],
            image_token_index=self.model.config.image_token_id,
        )
        payload = dict(inputs)
        if "attention_mask" in payload:
            payload["mask"] = payload.pop("attention_mask")
        output = self.model(**payload, logits_to_keep=1)
        logits = output.logits[0, -1, self.ids].astype(mx.float32)
        hidden = self.tap.last.astype(mx.float32)
        mx.eval(logits, hidden)
        return np.array(logits), np.array(hidden)
