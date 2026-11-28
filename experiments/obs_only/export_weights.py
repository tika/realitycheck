"""Offline export of the trained MLX checkpoint to a plain Transformers directory."""

import argparse, json, shutil
from pathlib import Path
import mlx.core as mx


def export(src, norm, out):
    out.mkdir(parents=True, exist_ok=True)
    for p in src.iterdir():
        if p.suffix in (".json", ".jinja") and p.name not in (
            "config.json",
            "model.safetensors.index.json",
        ):
            shutil.copyfile(p, out / p.name)
    cfg = json.loads((src / "config.json").read_text())
    quant = cfg.pop("quantization")
    cfg.pop("quantization_config", None)
    (out / "config.json").write_text(json.dumps(cfg))
    params = mx.load(str(src / "model.safetensors"))
    # Shard to bound peak memory while converting the model.
    shard = {}
    weight_map = {}
    count = 0
    size = 0

    def flush():
        nonlocal shard, count, size
        name = f"weights-{count:03d}.safetensors"
        mx.save_safetensors(str(out / name), shard, metadata={"format": "pt"})
        weight_map.update({k: name for k in shard})
        shard = {}
        count += 1
        size = 0
        mx.clear_cache()

    for k, v in params.items():
        if k.endswith((".biases", ".scales")):
            continue
        stem = k.removesuffix(".weight")
        if k.endswith(".weight") and stem + ".scales" in params:
            v = mx.dequantize(
                v,
                params[stem + ".scales"],
                params[stem + ".biases"],
                group_size=quant["group_size"],
                bits=quant["bits"],
            )
        if k == "language_model.model.norm.weight":
            v = mx.load(str(norm))["weight"]
        if k == "vision_tower.patch_embed.proj.weight":
            v = v.transpose(0, 4, 1, 2, 3)
        key = k.replace("language_model.model.", "model.language_model.").replace(
            "vision_tower.", "model.visual."
        )
        shard[key] = v
        size += v.nbytes
        if size >= 180_000_000:
            flush()
    if shard:
        flush()
    (out / "model.safetensors.index.json").write_text(
        json.dumps({"metadata": {}, "weight_map": weight_map})
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("norm", type=Path)
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    export(a.src, a.norm, a.out)
