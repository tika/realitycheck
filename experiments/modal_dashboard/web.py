"""Private Modal origin for the read-only dashboard."""

import os
import secrets
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
app = modal.App("joon-eval-dashboard")
volume = modal.Volume.from_name("joon-eval-dashboard-data")
replays = modal.Volume.from_name("joon-eval-dashboard-replays")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("fastapi[standard]")
    .add_local_dir(HERE / "static", "/site")
)


@app.function(
    image=image,
    volumes={"/data": volume, "/replays": replays},
    secrets=[modal.Secret.from_name("joon-eval-dashboard-login")],
    max_containers=2,
)
@modal.asgi_app()
def dashboard():
    import base64
    import threading

    from fastapi import FastAPI, Request
    from fastapi.responses import FileResponse, Response
    from fastapi.staticfiles import StaticFiles

    snapshot_lock = threading.Lock()
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    expected = (
        "Basic "
        + base64.b64encode(("team:" + os.environ["RC_DASH_PASSWORD"]).encode()).decode()
    ).encode()

    @api.middleware("http")
    async def authenticate(request: Request, call_next):
        if not secrets.compare_digest(
            request.headers.get("authorization", "").encode(), expected
        ):
            return Response(
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Reality Check"'},
            )
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @api.get("/dashboard.json")
    def data():
        with snapshot_lock:
            volume.reload()
            contents = Path("/data/dashboard.json").read_bytes()
        return Response(contents, media_type="application/json")

    @api.get("/fixture-{seed}.mp4")
    def replay(seed: int):
        path = Path("/replays") / f"fixture-{seed}.mp4"
        if not path.is_file():
            return Response(status_code=404)
        return FileResponse(path, media_type="video/mp4")

    api.mount("/", StaticFiles(directory="/site", html=True))
    return api
