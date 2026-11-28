"""Modal application for one Devin worker.

Generated once by modal-devin. This is application code and may be edited.
"""

import modal

from modal_devin import Worker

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
    .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"})
)

# Adds the modal-devin runtime after all user image customization.
image = worker.prepare_image(base_image)


@app.function(
    name="session",
    image=image,
    secrets=[devin_secret],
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
