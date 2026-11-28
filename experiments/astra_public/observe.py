"""Export the public starts supplied to the visual selector."""
from pathlib import Path
import os
import sys

from PIL import Image

ENGINE = Path(os.environ.get("RC_ENGINE_SRC", Path.home() / ".local/share/realitycheck/event-pack/engine"))
sys.path.insert(0, str(ENGINE))
from rc_engine.tasks.tabletop import TabletopEnv

ROOT = Path(__file__).resolve().parent
TASKS = ("bolt_to_tray", "bolt_and_nut_to_fixture")

if __name__ == "__main__":
    (ROOT / "starts").mkdir(exist_ok=True)
    for task in TASKS:
        env = TabletopEnv(task)
        env.render = False
        for seed in range(4):
            env.reset(seed)
            for camera in ("right", "left"):
                frame = env._grab(env.data, camera, (640, 360))
                Image.fromarray(frame).save(ROOT / "starts" / f"{task}-{seed}-{camera}.jpg", quality=95)
        env.close()
