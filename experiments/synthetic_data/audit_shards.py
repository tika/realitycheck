"""Verify independent train/held-out episode ranges and every frame in a set of shards."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tarfile

from PIL import Image


def audit(paths):
    seen = set()
    packs, generators, splits, states = set(), set(), Counter(), Counter()
    for path in paths:
        with tarfile.open(path) as archive:
            manifest = json.load(archive.extractfile("manifest.json"))
            config = manifest["config"]
            packs.add(config["pack"])
            generators.add(config["generator_sha256"])
            first, count = config["first"], config["count"]
            if manifest["frames"] != 2 * count or len(archive.getmembers()) != 3 * count + 1:
                raise ValueError(f"{path}: inconsistent archive inventory")
            for index in range(first, first + count):
                prefix = f"{index:07d}/"
                rows = json.load(archive.extractfile(prefix + "labels.json"))
                if rows["index"] != index or rows["seed"] in seen:
                    raise ValueError(f"{path}: duplicate seed or wrong index at {index}")
                seen.add(rows["seed"])
                splits[config["split"]] += 1
                states.update(r["state"] for r in rows["parts"] if r["name"] in ("target", "small_bolt", "nut", "washer"))
                if not rows["keypoints"] or not rows["parts"]:
                    raise ValueError(f"{path}: absent labels at {index}")
                for camera in ("left", "right"):
                    with Image.open(archive.extractfile(prefix + camera + ".jpg")) as im:
                        if im.size != (640, 360) or im.format != "JPEG":
                            raise ValueError(f"{path}: bad image at {index}/{camera}")
                        im.load()
    if len(packs) != 1 or len(generators) != 1:
        raise ValueError("mixed or missing engine/generator revisions")
    print(json.dumps(dict(episodes=len(seen), frames=2*len(seen), splits=splits, target_states=states,
                          pack=packs.pop(), generator=generators.pop()), indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("shards", type=Path, nargs="+")
    audit(p.parse_args().shards)
