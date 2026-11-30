"""Modal application for one Devin worker.

Generated once by modal-devin. This is application code and may be edited.
"""

import os
import re

import modal

from modal_devin import Worker

# CPU sandboxes render with OSMesa. Set OUTPOST_SESSION_GPU (e.g. "L4") at deploy time
# to reserve a GPU per session for MUJOCO_GL=egl rendering.
SESSION_GPU = os.environ.get("OUTPOST_SESSION_GPU") or None
if SESSION_GPU and not re.fullmatch(r"[A-Za-z0-9-]+!?(:[1-9][0-9]*)?", SESSION_GPU):
    raise ValueError(f"Invalid OUTPOST_SESSION_GPU={SESSION_GPU!r}; expected e.g. 'L4', 'H100!' or 'H100:2'")
# Forward the deploy-time value: the hosted function re-imports this module without the deploy shell env.
session_env = {"OUTPOST_SESSION_GPU": SESSION_GPU} if SESSION_GPU else None

worker = Worker.from_env(
    'realitycheck-mujoco',
    outpost_id='outpost_env-77921d198e8a4c8399a5f664c228138d',
    api_url='https://api.devin.ai',
)

app = modal.App(
    'modal-devin-realitycheck-mujoco',
    tags={"service": "modal-devin"},
)
devin_secret = modal.Secret.from_name('devin-outposts-token')
controller_image = worker.controller_image()

base_image = (
    worker.base_image()
    # MuJoCo 4.0.1 (the judged simulator version) with headless OSMesa/EGL rendering.
    .apt_install("libosmesa6", "libgl1", "libegl1", "libglfw3", "ripgrep", "build-essential")
    .uv_pip_install("mujoco==4.0.1", "numpy", "pillow", "safetensors", "fastapi", "uvicorn", "modal")
    # NVIDIA "graphics" capability lets EGL create a GPU context when a GPU is reserved.
    .env({"MUJOCO_GL": "egl" if SESSION_GPU else "osmesa", "NVIDIA_DRIVER_CAPABILITIES": "all"})
)

# Adds the modal-devin runtime after all user image customization.
image = worker.prepare_image(base_image)


@app.function(
    name="session",
    image=image,
    secrets=[devin_secret],
    env=session_env,
    timeout=worker.session_function_timeout_seconds,
)
def session(session_id: str) -> None:
    worker.run_session(
        session_id,
        app=app,
        image=image,
        # Sandbox options are typed from modal.Sandbox.create:
        cpu=8,
        memory=16384,
        gpu=SESSION_GPU,
    )


@app.function(
    name="scheduler",
    image=controller_image,
    secrets=[devin_secret],
    schedule=modal.Period(seconds=worker.settings.scheduler_interval_seconds),
    max_containers=1,
)
def scheduler() -> None:
    worker.dispatch_pending_sessions(session.spawn)
