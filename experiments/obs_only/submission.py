"""Materialize only the observation policy and public drawings into an offline submission."""

import argparse
import json
import shutil
from pathlib import Path


def build(out):
    out.mkdir(parents=True, exist_ok=False)
    package = out / "camera_policy"
    package.mkdir()
    (package / "__init__.py").touch()
    for file in (
        "backends.py",
        "selector.py",
        "policy.py",
        "motion.py",
        "registration.py",
        "vision.py",
        "proposals.py",
        "robot.json",
    ):
        shutil.copyfile(Path(__file__).with_name(file), package / file)
    (out / "manifest.json").write_text(
        json.dumps(
            dict(
                contract="v0",
                schema_version=3,
                entry_point="camera_policy.policy:CameraPolicy",
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    build(p.parse_args().out)
