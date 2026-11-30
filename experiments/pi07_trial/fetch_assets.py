"""Stage the pinned, public inference assets and author code on a Modal volume."""

import modal

app = modal.App("joon-pi07-checkpoints")
volume = modal.Volume.from_name("joon-pi07-rc", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "huggingface_hub==0.36.0"
)


@app.function(image=image, volumes={"/cache": volume}, timeout=1800)
def stage():
    from pathlib import Path
    from urllib.request import urlretrieve

    from huggingface_hub import hf_hub_download

    base = Path("/cache")
    files = [
        (
            "lerobot/pi05_base",
            "22c30e5b34f9e7ab738b1b34fc2fc5ecfe2d28f0",
            "base",
            ["model.safetensors"],
        ),
        (
            "hanbin5/pi07-ll-b1k-200k",
            "c4c6946a9e61a9826616977a037a7e28526fcb6b",
            "expert",
            ["model.safetensors", "stats.json", "config.json"],
        ),
    ]
    for repo, revision, folder, names in files:
        for name in names:
            path = hf_hub_download(
                repo, name, revision=revision, local_dir=base / folder
            )
            print(repo, name, Path(path).stat().st_size, flush=True)
    urlretrieve(
        "https://raw.githubusercontent.com/inner-king/policy/ec298b7ebe46880abe4264032db9c98b1988485c/pi07/src/pi07/models.py",
        base / "models.py",
    )
    urlretrieve(
        "https://storage.googleapis.com/big_vision/paligemma_tokenizer.model",
        base / "tokenizer.model",
    )
    volume.commit()


@app.local_entrypoint()
def main():
    stage.remote()
