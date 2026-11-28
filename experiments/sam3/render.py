"""Render start-of-episode camera views for SAM 3 tests: PYTHONPATH=../es python render.py [seeds...]"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "es"))
import rollout  # noqa: E402
from PIL import Image  # noqa: E402

FRAMES = os.environ.get("FRAMES_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "frames"))  # user-owned, not shared /tmp

if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1:]] or [100, 103, 105]
    os.makedirs(FRAMES, exist_ok=True)
    env = rollout.get_env("bolt_and_nut_to_fixture")
    env.render = True
    meta = {"frames": [], "poses": {}}
    for seed in seeds:
        obs = env.reset(seed)
        for name, img in obs.images.items():
            fname = f"s{seed}_{name}.png"
            Image.fromarray(img).save(os.path.join(FRAMES, fname))
            meta["frames"].append(fname)
        meta["poses"][seed] = {k: env.part_pose(k)[0].round(4).tolist() for k in ("small_bolt", "large_bolt", "nut")}
    json.dump(meta, open(os.path.join(FRAMES, "meta.json"), "w"))
    print(f"wrote {len(seeds) * 3} frames to {FRAMES}")
    os._exit(0)  # skip the OSMesa context teardown, which can raise at interpreter exit
