from __future__ import annotations

from modal_rc.common import WORKSPACE_DIR, app, image, volume


@app.function(image=image, gpu="L4", volumes={WORKSPACE_DIR: volume}, timeout=300)
def smoke() -> dict:
    import av
    import cv2
    import mink
    import mujoco
    import numpy as np
    import torch
    import ultralytics
    from rc_engine.tasks.tabletop import KIT, TabletopEnv

    env = TabletopEnv("bolt_and_nut_to_fixture")
    obs = env.reset(0)

    # Verify EGL segmentation rendering works
    renderer = mujoco.Renderer(env.model, height=360, width=640)
    renderer.update_scene(env.data, camera="wrist")
    rgb = renderer.render()
    renderer.enable_segmentation_rendering()
    seg = renderer.render()
    renderer.close()
    env.close()

    return {
        "torch": torch.__version__,
        "cuda": torch.cuda.is_available(),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "mujoco": mujoco.__version__,
        "mink": getattr(mink, "__version__", "installed"),
        "ultralytics": ultralytics.__version__,
        "cv2": cv2.__version__,
        "av": av.__version__,
        "kit_parts": sorted(KIT.keys()),
        "rgb_shape": list(rgb.shape),
        "seg_shape": list(seg.shape),
        "unique_geoms": int(np.unique(seg[:, :, 0]).size),
        "obs_views": sorted(obs.images.keys()),
    }


@app.local_entrypoint()
def main() -> None:
    res = smoke.remote()
    for k, v in res.items():
        print(f"{k}: {v}")
