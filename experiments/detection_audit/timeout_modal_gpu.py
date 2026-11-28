"""Run timeout_audit.py on Modal GPU (CUDA + EGL) and probe RuntimeServer HTTP/TLS transport on Linux."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

CACHE = Path("/Users/keanu/.cache/keanudevin-audit")
AUDIT_DIR = Path("/Users/keanu/hackathons/keanudevin-detection-audit/experiments/detection_audit")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "openssl")
    .pip_install(
        "torch==2.14.1",
        "torchvision==0.29.1",
        "mujoco==4.0.1",
        "numpy==2.2.6",
        "pillow==13.0.0",
        "ultralytics==8.4.216",
        "opencv-python-headless==4.13.0.92",
        "scipy==1.18.1",
        "httpx==0.28.1",
    )
    .env({
        "YOLO_OFFLINE": "1",
        "YOLO_CONFIG_DIR": "/tmp/ultralytics",
        "NVIDIA_DRIVER_CAPABILITIES": "all",
        "MUJOCO_GL": "egl",
        "PYOPENGL_PLATFORM": "egl",
    })
)

if CACHE.is_dir():
    image = (
        image.add_local_dir(str(CACHE / "pack/reality-check-practice/engine/rc_engine"), "/pack/engine/rc_engine", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "pack/reality-check-practice/runner/rc_runner"), "/pack/runner/rc_runner", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "rc-policy-top/opt/venv/lib/python3.12/site-packages"), "/runtime_site", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "pub-e058d1d/policy"), "/pub-e058d1d/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "pub-e058d1d/manifest.json"), "/pub-e058d1d/manifest.json")
        .add_local_dir(str(CACHE / "pub-58fc8df/policy"), "/pub-58fc8df/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "pub-58fc8df/manifest.json"), "/pub-58fc8df/manifest.json")
        .add_local_dir(str(CACHE / "weights-9f4e585/rc_v1"), "/weights-9f4e585/rc_v1")
        .add_local_dir(str(CACHE / "weights-0967484/rc_v1"), "/weights-0967484/rc_v1")
        .add_local_dir(str(CACHE / "weights-0967484/ring_act"), "/weights-0967484/ring_act")
        .add_local_file(str(CACHE / "matrix_pr20.py"), "/work/matrix_pr20.py")
        .add_local_file(str(AUDIT_DIR / "timeout_audit.py"), "/work/timeout_audit.py")
    )

app = modal.App("keanudevin-timeout-audit", image=image)

GPU_TASKS = [
    "bolt_to_tray",
    "bolt_and_nut_to_fixture",
    "tray_16_standing",
    "tray_24_leaning",
    "bore_16",
    "bore_24",
    "bore_30",
    "pocket_24",
    "pocket_30",
    "pocket_36",
    "pair_16_36_any",
    "pair_24_36_any",
    "stand_16",
    "stand_30",
    "ring_24",
    "stack_24",
]


@app.function(gpu=["L40S", "A10G", "L4"], timeout=900, cpu=4)
def run_gpu_shard(build: str, shard_k: int, shard_n: int) -> dict:
    import subprocess
    import torch

    pol_dir = "/pub-e058d1d" if build == "e058d1d" else "/pub-58fc8df"
    w_dir = "/weights-9f4e585" if build == "e058d1d" else "/weights-0967484"
    out_dir = Path(f"/tmp/out-{build}-{shard_k}")
    cmd = [
        sys.executable,
        "/work/timeout_audit.py",
        "run",
        "--engine", "/pack/engine",
        "--runner", "/pack/runner",
        "--runtime-site", "/runtime_site",
        "--policy", pol_dir,
        "--weights", w_dir,
        "--matrix", "/work/matrix_pr20.py",
        "--seeds", "0:2",
        "--shard", f"{shard_k}/{shard_n}",
        "--tasks", ",".join(GPU_TASKS),
        "--device", "cuda",
        "--slow-ms", "25.0",
        "--out", str(out_dir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"gpu shard failed ({proc.returncode}):\n{proc.stdout[-1500:]}\n{proc.stderr[-1500:]}")
    eps = [json.loads(x) for p in out_dir.glob("episodes-*.jsonl") for x in p.read_text().splitlines() if x.strip()]
    slow = [json.loads(x) for p in out_dir.glob("slow-calls-*.jsonl") for x in p.read_text().splitlines() if x.strip()]
    return {
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "episodes": eps,
        "slow": slow,
    }


@app.function(timeout=300, cpu=4)
def probe_linux_transport(n_calls: int = 32000) -> dict:
    """Test RuntimeServer (HTTP/1.0, listen(5)) vs HTTP/1.1 keep-alive under rapid 200 KB /act calls on Linux."""
    import subprocess
    import tempfile
    import threading
    import time

    sys.path[:0] = ["/pack/engine", "/pack/runner", "/runtime_site"]
    from rc_engine.episode import EpisodeManager
    from rc_engine.tasks import tabletop
    from rc_runner.episode import build_envelope
    from rc_runner.policy_client import PolicyClient, PolicyFailure
    from rc_runtime.server import RuntimeServer
    from rc_sdk.policy import Policy
    from rc_sdk.transport import tls_server_context

    env = tabletop.TabletopEnv("bolt_to_tray")
    mgr = EpisodeManager({"bolt_to_tray": env}, jpeg_quality=90)
    rst = mgr.reset({"task_id": "bolt_to_tray", "seed": 0, "camera_configuration": "three_view"})
    env.close()
    obs = rst["observation"]

    class FastHoldPolicy(Policy):
        def load(self) -> None:
            pass

        def act(self, observation: dict) -> dict:
            return {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}

    def read_proc(p: str) -> str:
        try:
            return Path(p).read_text().strip()
        except OSError:
            return "n/a"

    port_range = read_proc("/proc/sys/net/ipv4/ip_local_port_range")
    fin_timeout = read_proc("/proc/sys/net/ipv4/tcp_fin_timeout")
    somaxconn = read_proc("/proc/sys/net/core/somaxconn")

    results = {"ip_local_port_range": port_range, "tcp_fin_timeout": fin_timeout, "somaxconn": somaxconn, "modes": {}}

    for mode in ("http10_default", "http10_tls", "http11_keepalive"):
        tls_ctx = None
        td = tempfile.TemporaryDirectory()
        if mode == "http10_tls":
            cert, key = f"{td.name}/c.pem", f"{td.name}/k.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "1", "-subj", "/CN=127.0.0.1"],
                check=True,
                capture_output=True,
            )
            tls_ctx = tls_server_context({"RC_POLICY_TLS_CERT": cert, "RC_POLICY_TLS_KEY": key})

        srv = RuntimeServer("127.0.0.1", 0, lambda: FastHoldPolicy(), tls_context=tls_ctx)
        if mode == "http11_keepalive":
            class H11(srv.RequestHandlerClass):
                protocol_version = "HTTP/1.1"
            srv.RequestHandlerClass = H11
        srv.RequestHandlerClass.log_message = lambda self, fmt, *args: None
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        srv.start_load()
        srv.wait_loaded(10.0)

        scheme = "https" if tls_ctx else "http"
        import httpx
        client = PolicyClient(f"{scheme}://127.0.0.1:{port}", act_timeout=90.0, connect_timeout=5.0, retries=0,
                              container_alive=lambda: th.is_alive())
        if tls_ctx:
            client._http.close()
            client._http = httpx.Client(base_url=f"{scheme}://127.0.0.1:{port}", verify=False,
                                        timeout=httpx.Timeout(90.0, connect=5.0))

        t0 = time.perf_counter()
        failures = []
        lat_ms = []
        body0 = build_envelope({**obs, "step": 0}, "ep-stress", 0)
        # Pre-build 8 step bodies and cycle step headers/echo accurately
        for i in range(n_calls):
            body = build_envelope({**obs, "step": i}, "ep-stress", i) if i < 3 else body0.replace(b'"step":0', f'"step":{i}'.encode())
            try:
                r = client.act(body, episode_id="ep-stress", step=i, token="tok", timeout=90.0, retries=0)
                lat_ms.append(r.request_seconds * 1000.0)
            except PolicyFailure as pf:
                failures.append({"call": i, "elapsed_s": round(time.perf_counter() - t0, 2), "code": pf.code, "attempts": pf.attempts})
                if len(failures) >= 5:
                    break
        elapsed = time.perf_counter() - t0
        client.close()
        srv.shutdown()
        srv.server_close()
        td.cleanup()
        import numpy as np
        arr = np.asarray(lat_ms, float) if lat_ms else np.zeros(1)
        results["modes"][mode] = {
            "attempted": i + 1,
            "ok": len(lat_ms),
            "Body_bytes": len(body0),
            "elapsed_s": round(elapsed, 2),
            "p50_ms": round(float(np.percentile(arr, 50)), 2),
            "p95_ms": round(float(np.percentile(arr, 95)), 2),
            "max_ms": round(float(arr.max()), 2),
            "failures": failures,
        }
    return results


@app.local_entrypoint()
def main(out: str = "/Users/keanu/.cache/keanudevin-audit/timeout-modal-gpu"):
    out_p = Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    probe_fut = probe_linux_transport.spawn(32000)
    shard_args = [("e058d1d", k, 2) for k in range(2)] + [("58fc8df", k, 2) for k in range(2)]
    shard_res = list(run_gpu_shard.starmap(shard_args))
    for idx, (build, k, n) in enumerate(shard_args):
        bdir = out_p / build
        bdir.mkdir(parents=True, exist_ok=True)
        res = shard_res[idx]
        (bdir / f"episodes-{k}of{n}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in res["episodes"]))
        (bdir / f"slow-calls-{k}of{n}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in res["slow"]))
        print(f"GPU {build} shard {k}/{n} on {res['gpu_name']}: {len(res['episodes'])} eps, {len(res['slow'])} slow calls")
    probe = probe_fut.get()
    (out_p / "linux_transport_probe.json").write_text(json.dumps(probe, indent=2))
    print("LINUX PROBE:", json.dumps(probe, indent=2))
