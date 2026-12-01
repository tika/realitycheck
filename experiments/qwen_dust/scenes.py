"""Generate labeled development starts; only RGB and target names go to test inference."""

import argparse
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "astra_public"))
from observe import ROOT, TASKS, TabletopEnv

SPLITS = {"train": range(100, 120), "validation": range(200, 204), "test": range(4)}


def project(env, world):
    camera = env.model.camera("right").id
    xyz = env.data.cam_xmat[camera].reshape(3, 3).T @ (
        world - env.data.cam_xpos[camera]
    )
    f = 180 / np.tan(np.deg2rad(env.model.cam_fovy[camera] / 2))
    return [float(319.5 - f * xyz[0] / xyz[2]), float(179.5 + f * xyz[1] / xyz[2])]


def dataset(out):
    out.mkdir(parents=True, exist_ok=True)
    for split, seeds in SPLITS.items():
        folder = out / split
        folder.mkdir(exist_ok=True)
        rows, truth = [], {}
        for task in TASKS:
            env = TabletopEnv(task)
            env.render = False
            for seed in seeds:
                env.reset(seed)
                episode = f"{task}-{seed}"
                image = episode + ".jpg"
                if split == "test":
                    shutil.copyfile(
                        ROOT / "starts" / f"{episode}-right.jpg", folder / image
                    )
                else:
                    Image.fromarray(env._grab(env.data, "right", (640, 360))).save(
                        folder / image, quality=95
                    )
                for goal in env.task.goals:
                    name = goal.part
                    row = {
                        "id": episode + "/" + name,
                        "episode": episode,
                        "part": name,
                        "image": image,
                    }
                    truth[row["id"]] = project(env, env.part_pose(name)[0])
                    rows.append(row)
            env.close()
        (folder / "inputs.json").write_text(json.dumps(rows, indent=2) + "\n")
        (folder / "labels.json").write_text(json.dumps(truth, indent=2) + "\n")
        print(split, len(rows), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    dataset(p.parse_args().out)
