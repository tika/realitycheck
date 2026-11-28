"""Wall-time and transport audit of every /act call on snowcodeer/realitycheck-policy@e058d1d.

Plays the published policy through the judged image's own HTTP server (rc_runtime.server.RuntimeServer,
extracted from ghcr.io/lucasucal/rc-policy v13) and the organisers' own PolicyClient (retries=0,
connect_timeout=5.0, act_timeout=90.0) + build_envelope, against the current pack's EpisodeManager with
RC_SAFETY_STOP=enforce, one task loaded at a time.

Records, for every /act call:
  - client_ms: end-to-end HTTP round-trip seen by PolicyClient.act (what the 90 s judged budget counts)
  - inner_ms:  wall time inside NataliePolicyV1.act
  - phase_before -> phase_after, mover stage_before -> stage_after, goal index
  - sub-call breakdown inside act(): detect_parts, detect_seats, classical_parts, calibrate_sides,
    classify_bolt_pose, path_upright, path_solve
  - any transport error or stall (>5 s watchdog dumps all thread stacks)
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import socket
import sys
import threading
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

PUBLIC = ("bolt_to_tray", "bolt_and_nut_to_fixture")


def load_matrix(path: str) -> dict:
    spec = importlib.util.spec_from_file_location("pr20_matrix", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.matrix()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def dump_stacks(label: str) -> str:
    lines = [f"=== STACK DUMP ({label}) at {time.strftime('%H:%M:%S')} ==="]
    frames = sys._current_frames()
    for th in threading.enumerate():
        f = frames.get(th.ident)
        lines.append(f"-- Thread {th.name} (daemon={th.daemon}, ident={th.ident}) --")
        if f is not None:
            lines.extend(traceback.format_stack(f))
    text = "\n".join(lines)
    print(text, file=sys.stderr, flush=True)
    return text


def instrument_policy(policy: Any, trace_box: dict) -> None:
    """Wrap expensive sub-calls on `policy` to accumulate per-step wall times without altering behaviour."""

    def wrap_method(obj: Any, attr: str, key: str) -> None:
        orig = getattr(obj, attr)

        def wrapped(*args: Any, **kwargs: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return orig(*args, **kwargs)
            finally:
                dt = (time.perf_counter() - t0) * 1000.0
                cur = trace_box.get("sub")
                if cur is not None:
                    cur[key] = cur.get(key, 0.0) + dt
                    cur[key + "_n"] = cur.get(key + "_n", 0) + 1

        setattr(obj, attr, wrapped)

    wrap_method(policy.perc, "detect_parts", "detect_parts_ms")
    wrap_method(policy.perc, "detect_seats", "detect_seats_ms")
    wrap_method(policy.perc, "calibrate_sides", "calibrate_sides_ms")
    if hasattr(policy.perc, "classical_parts"):
        wrap_method(policy.perc, "classical_parts", "classical_parts_ms")
    if getattr(policy, "fixture_refiner", None) is not None:
        wrap_method(policy.fixture_refiner, "fit_pose", "fixture_fit_ms")
        wrap_method(policy.fixture_refiner, "calibrate_right", "fixture_right_ms")

    import policy.rc_v1.bolt_strategies as bs
    import policy.rc_v1.insert_plan as ip

    if not getattr(bs, "_kd_wrapped", False):
        orig_cbp = bs.classify_bolt_pose

        def cbp(*a: Any, **kw: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return orig_cbp(*a, **kw)
            finally:
                cur = trace_box.get("sub")
                if cur is not None:
                    cur["classify_pose_ms"] = cur.get("classify_pose_ms", 0.0) + (time.perf_counter() - t0) * 1000.0

        bs.classify_bolt_pose = cbp
        bs._kd_wrapped = True

    if not getattr(ip._Path, "_kd_wrapped", False):
        orig_up = ip._Path.upright
        orig_sv = ip._Path.solve

        def upright(self: Any, *a: Any, **kw: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return orig_up(self, *a, **kw)
            finally:
                cur = trace_box.get("sub")
                if cur is not None:
                    cur["upright_ms"] = cur.get("upright_ms", 0.0) + (time.perf_counter() - t0) * 1000.0
                    cur["upright_n"] = cur.get("upright_n", 0) + 1

        def solve(self: Any, *a: Any, **kw: Any) -> Any:
            t0 = time.perf_counter()
            try:
                return orig_sv(self, *a, **kw)
            finally:
                cur = trace_box.get("sub")
                if cur is not None:
                    cur["ik_solve_ms"] = cur.get("ik_solve_ms", 0.0) + (time.perf_counter() - t0) * 1000.0
                    cur["ik_solve_n"] = cur.get("ik_solve_n", 0) + 1

        ip._Path.upright = upright
        ip._Path.solve = solve
        ip._Path._kd_wrapped = True


def stage_name(st: Any) -> str:
    if st is None or isinstance(st, str):
        return "-"
    mover = getattr(st, "mover", None)
    if mover is None:
        return "-"
    if mover.i < len(mover.stages):
        return str(mover.stages[mover.i].name)
    return "done"


def load_entry_policy(policy_root: Path) -> Any:
    import importlib

    manifest = json.loads((policy_root / "manifest.json").read_text())
    mod_name, _, cls_name = manifest["entry_point"].partition(":")
    cls = getattr(importlib.import_module(mod_name), cls_name)
    return cls()


def run_shard(a: argparse.Namespace) -> None:
    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ.setdefault("MUJOCO_GL", "cgl" if sys.platform == "darwin" else "egl")
    os.environ["YOLO_OFFLINE"] = "1"
    os.environ["RC_WEIGHTS_DIR"] = str(Path(a.weights).resolve())

    # Put pack engine + runner + extracted rc_runtime + published policy on sys.path.
    sys.path[:0] = [
        str(Path(a.engine).resolve()),
        str(Path(a.runner).resolve()),
        str(Path(a.runtime_site).resolve()),
        str(Path(a.policy).resolve()),
    ]

    from rc_engine.episode import EpisodeManager
    from rc_engine.tasks import tabletop
    from rc_runner.episode import build_envelope
    from rc_runner.policy_client import PolicyClient, PolicyFailure
    from rc_runtime.server import RuntimeServer

    trace_box: dict[str, Any] = {}
    holder: dict[str, Any] = {}

    def loader() -> Any:
        t0 = time.perf_counter()
        pol = load_entry_policy(Path(a.policy).resolve())
        pol.load()
        rc = getattr(pol, "rc", pol)
        if a.device and hasattr(rc, "perc"):
            rc.perc.device = a.device
        holder["load_s"] = round(time.perf_counter() - t0, 3)
        if hasattr(rc, "perc"):
            instrument_policy(rc, trace_box)
        if hasattr(pol, "delegates"):
            for dname, sf_obj in pol.delegates.items():
                orig_d = sf_obj.delegate.act

                def wrap_del(obs: dict[str, Any], _orig: Any = orig_d, _n: str = dname) -> Any:
                    td = time.perf_counter()
                    try:
                        return _orig(obs)
                    finally:
                        cur = trace_box.get("sub")
                        if cur is not None:
                            cur[f"delegate_{_n}_ms"] = cur.get(f"delegate_{_n}_ms", 0.0) + (time.perf_counter() - td) * 1000.0

                sf_obj.delegate.act = wrap_del
        orig_act = pol.act

        def ep_state(ep_id: str) -> Any:
            st = pol.episodes.get(ep_id)
            if isinstance(st, str) and hasattr(pol, "rc"):
                return pol.rc.episodes.get(ep_id)
            return st

        def timed_act(obs: dict[str, Any]) -> dict[str, Any]:
            ep_id = str(obs.get("episode_id"))
            st_before = ep_state(ep_id)
            ph_b = getattr(st_before, "phase", "new") if st_before is not None else "new"
            sg_b = stage_name(st_before)
            gi_b = getattr(st_before, "gi", 0) if st_before is not None else 0
            notes_b = len(st_before.notes) if st_before is not None and hasattr(st_before, "notes") else 0
            sub: dict[str, float] = {}
            trace_box["sub"] = sub
            t_in = time.perf_counter()
            try:
                return orig_act(obs)
            finally:
                inner_ms = (time.perf_counter() - t_in) * 1000.0
                trace_box["sub"] = None
                st_after = ep_state(ep_id)
                ph_a = getattr(st_after, "phase", "?") if st_after is not None else "?"
                sg_a = stage_name(st_after)
                gi_a = getattr(st_after, "gi", -1) if st_after is not None else -1
                new_notes = st_after.notes[notes_b:] if st_after is not None and hasattr(st_after, "notes") else []
                trace_box["last"] = {
                    "inner_ms": round(inner_ms, 3),
                    "phase_before": ph_b,
                    "phase_after": ph_a,
                    "stage_before": sg_b,
                    "stage_after": sg_a,
                    "gi_before": gi_b,
                    "gi_after": gi_a,
                    "notes": "; ".join(new_notes),
                    "sub": {k: round(v, 2) if isinstance(v, float) else v for k, v in sub.items()},
                }

        pol.act = timed_act
        holder["policy"] = pol
        return pol

    port = free_port()
    server = RuntimeServer("127.0.0.1", port, loader)
    server.log_message = lambda *args, **kwargs: None  # quiet per-step stdout spam
    # Silence _Handler.log_message too so stdout I/O doesn't distort local benchmark logs
    server.RequestHandlerClass.log_message = lambda self, fmt, *args: None
    srv_thread = threading.Thread(target=server.serve_forever, name="rc-runtime-srv", daemon=True)
    srv_thread.start()
    server.start_load()
    server.wait_loaded(timeout=120.0)
    if not server.ready.is_set():
        raise RuntimeError(f"policy failed to load: {server.load_error}")

    client = PolicyClient(
        f"http://127.0.0.1:{port}",
        act_timeout=90.0,
        connect_timeout=5.0,
        retries=0,
        container_alive=lambda: srv_thread.is_alive(),
    )
    # 3 untimed warmup calls, exactly as judged evaluation sends (practice.py:372).
    matrix_tasks = load_matrix(a.matrix)
    all_tasks = list(PUBLIC) + [k for k in matrix_tasks if not k.endswith(("_bn", "_nb"))]
    if a.tasks:
        want = set(a.tasks.split(","))
        all_tasks = [t for t in all_tasks if t in want]
    k, n = map(int, a.shard.split("/"))
    first, last = map(int, a.seeds.split(":"))
    my_tasks = all_tasks[k::n]

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ep_path = out / f"episodes-{k}of{n}.jsonl"
    slow_path = out / f"slow-calls-{k}of{n}.jsonl"
    done = set()
    if ep_path.exists():
        done = {(r["task"], r["seed"]) for r in map(json.loads, ep_path.read_text().splitlines()) if r.get("task")}

    warmed = False
    with open(ep_path, "a") as ef, open(slow_path, "a") as sf:
        for task in my_tasks:
            seeds = [s for s in range(first, last) if (task, s) not in done]
            if not seeds:
                continue
            env = (
                tabletop.TabletopEnv(task)
                if task in PUBLIC
                else tabletop.TabletopEnv(tabletop.TableTask.from_json(matrix_tasks[task], default_visibility="public"))
            )
            mgr = EpisodeManager({task: env}, jpeg_quality=90)
            try:
                if not warmed:
                    rst = mgr.reset({"task_id": task, "seed": 0, "camera_configuration": "three_view"})
                    body = build_envelope(rst["observation"], "warmup-0", 0)
                    for wi in range(3):
                        wbody = build_envelope(rst["observation"], f"warmup-{wi}", 0)
                        client.act(wbody, episode_id=f"warmup-{wi}", step=0, token="warmup", timeout=30.0, retries=0)
                    warmed = True

                for seed in seeds:
                    ep_t0 = time.perf_counter()
                    rst = mgr.reset({"task_id": task, "seed": seed, "camera_configuration": "three_view", "max_steps": 1200})
                    ep_id = rst["episode_id"]
                    obs = rst["observation"]
                    step = 0
                    ep_done = False
                    act_elapsed = 0.0
                    calls_ms: list[float] = []
                    inners_ms: list[float] = []
                    slow_this_ep: list[dict[str, Any]] = []
                    transport_failure = None
                    stalled = False
                    hold_streak = 0
                    sim_skipped_holds = 0
                    end_reason = "done"
                    score = 0.0
                    success = False
                    stop_info = None

                    while not ep_done and step < 1200:
                        obs_step = {**obs, "step": step}
                        body = build_envelope(obs_step, ep_id, step)
                        budget = max(0.001, 90.0 - act_elapsed)
                        watchdog_fired = []
                        timer = threading.Timer(5.0, lambda s=step: watchdog_fired.append(dump_stacks(f"{task} s{seed} step {s}")))
                        timer.daemon = True
                        timer.start()
                        t_call = time.perf_counter()
                        try:
                            res = client.act(body, episode_id=ep_id, step=step, token="tok", timeout=budget, retries=0)
                        except PolicyFailure as pf:
                            dt_s = time.perf_counter() - t_call
                            act_elapsed += dt_s
                            transport_failure = {
                                "step": step,
                                "code": pf.code,
                                "reason": getattr(pf, "reason", None),
                                "message": str(pf),
                                "attempts": pf.attempts,
                                "elapsed_s": round(act_elapsed, 3),
                            }
                            end_reason = pf.code
                            break
                        finally:
                            timer.cancel()
                        if watchdog_fired:
                            stalled = True

                        client_ms = res.request_seconds * 1000.0
                        act_elapsed += res.request_seconds
                        last_tr = trace_box.get("last") or {}
                        inner_ms = float(last_tr.get("inner_ms", 0.0))
                        calls_ms.append(client_ms)
                        inners_ms.append(inner_ms)

                        if client_ms >= a.slow_ms or inner_ms >= a.slow_ms or watchdog_fired:
                            rec = {
                                "task": task,
                                "seed": seed,
                                "step": step,
                                "client_ms": round(client_ms, 2),
                                "inner_ms": round(inner_ms, 2),
                                **last_tr,
                            }
                            slow_this_ep.append(rec)
                            sf.write(json.dumps(rec) + "\n")
                            sf.flush()

                        if act_elapsed >= 90.0:
                            end_reason = "act_budget_exceeded"
                            break

                        # Once the policy is in terminal "hold" for >=15 steps, the arm is stationary and
                        # NataliePolicyV1 never leaves "hold": keep sending all remaining HTTP /act calls up to
                        # step 1200 (testing full HTTP + policy.act behaviour) while skipping redundant CGL renders
                        # when --fast-hold is enabled.
                        if last_tr.get("phase_after") == "hold":
                            hold_streak += 1
                        else:
                            hold_streak = 0

                        if a.fast_hold and hold_streak > 15:
                            step += 1
                            sim_skipped_holds += 1
                            if step >= 1200:
                                end_reason = "step_limit"
                                break
                            continue

                        stepped = mgr.step({"episode_id": ep_id, "step": step, "action": res.action})
                        step = int(stepped["step"])
                        ep_done = bool(stepped["done"])
                        obs = stepped["observation"]
                        info = stepped.get("info") or {}
                        score = float(stepped.get("score") or 0.0)
                        success = bool(stepped.get("success"))
                        if info.get("protective_stop"):
                            stop_info = info["protective_stop"]
                            end_reason = "protective_stop"
                        elif ep_done and not success and step >= 1200:
                            end_reason = "step_limit"

                    arr_c = np.asarray(calls_ms, float) if calls_ms else np.zeros(1)
                    arr_i = np.asarray(inners_ms, float) if inners_ms else np.zeros(1)
                    ep_rec = {
                        "task": task,
                        "seed": seed,
                        "steps": len(calls_ms),
                        "sim_skipped_holds": sim_skipped_holds,
                        "success": success,
                        "score": round(score, 2),
                        "end_reason": end_reason,
                        "protective_stop": stop_info,
                        "transport_failure": transport_failure,
                        "stalled_over_5s": stalled,
                        "act_total_s": round(act_elapsed, 3),
                        "client_p50_ms": round(float(np.percentile(arr_c, 50)), 2),
                        "client_p95_ms": round(float(np.percentile(arr_c, 95)), 2),
                        "client_max_ms": round(float(arr_c.max()), 2),
                        "inner_p50_ms": round(float(np.percentile(arr_i, 50)), 2),
                        "inner_p95_ms": round(float(np.percentile(arr_i, 95)), 2),
                        "inner_max_ms": round(float(arr_i.max()), 2),
                        "n_over_100ms": int((arr_c >= 100.0).sum()),
                        "n_over_300ms": int((arr_c >= 300.0).sum()),
                        "slowest": max(slow_this_ep, key=lambda r: r["client_ms"], default=None),
                        "wall_s": round(time.perf_counter() - ep_t0, 2),
                    }
                    ef.write(json.dumps(ep_rec) + "\n")
                    ef.flush()
                print(f"[{k}/{n}] {task}: {len(seeds)} eps done", flush=True)
            finally:
                env.close()

    client.close()
    server.shutdown()
    server.server_close()


def report(out: Path) -> str:
    eps = [json.loads(line) for p in sorted(out.glob("episodes-*.jsonl")) for line in p.read_text().splitlines() if line.strip()]
    slow = [json.loads(line) for p in sorted(out.glob("slow-calls-*.jsonl")) for line in p.read_text().splitlines() if line.strip()]
    max_c = np.array([e["client_max_ms"] for e in eps], float)
    max_i = np.array([e["inner_max_ms"] for e in eps], float)
    tot_s = np.array([e["act_total_s"] for e in eps], float)
    total_calls = sum(e["steps"] for e in eps)
    tfails = [e for e in eps if e["transport_failure"]]
    stalls = [e for e in eps if e["stalled_over_5s"]]
    over300 = [s for s in slow if s["client_ms"] >= 300.0 or s["inner_ms"] >= 300.0]

    lines = [
        f"# Policy /act timing & timeout audit: {len(eps)} episodes, {len({e['task'] for e in eps})} tasks, {total_calls:,} /act calls",
        "",
        f"- Transport failures (`policy_timeout` / `TransportError` with `retries=0`): **{len(tfails)}**",
        f"- Watchdog stalls (>5 s in a single call): **{len(stalls)}**",
        f"- Cumulative `/act` seconds per episode (judged cap 90.0 s): median **{np.median(tot_s):.2f} s**, p90 **{np.percentile(tot_s, 90):.2f} s**, max **{tot_s.max():.2f} s**",
        f"- Slowest `/act` call per episode (HTTP client round-trip): min **{max_c.min():.1f} ms**, p50 **{np.median(max_c):.1f} ms**, p90 **{np.percentile(max_c, 90):.1f} ms**, p99 **{np.percentile(max_c, 99):.1f} ms**, max **{max_c.max():.1f} ms**",
        f"- Slowest `policy.act()` inner time per episode: p50 **{np.median(max_i):.1f} ms**, p90 **{np.percentile(max_i, 90):.1f} ms**, p99 **{np.percentile(max_i, 99):.1f} ms**, max **{max_i.max():.1f} ms**",
        f"- Calls >= 300 ms across all {total_calls:,} calls: **{len(over300)}** (calls >= 100 ms: **{sum(e['n_over_100ms'] for e in eps)}**)",
        "",
        "## Slowest call per episode: distribution by what that step was doing",
        "",
        "| phase transition | stage | episodes | median max_ms | p90 max_ms | worst ms |",
        "|---|---|---|---|---|---|",
    ]
    by_kind: dict[tuple[str, str], list[float]] = defaultdict(list)
    for e in eps:
        sl = e.get("slowest")
        key = (f"{sl['phase_before']}->{sl['phase_after']}", f"{sl['stage_before']}->{sl['stage_after']}") if sl else ("none (<threshold)", "-")
        by_kind[key].append(e["client_max_ms"])
    for (ph, sg), vals in sorted(by_kind.items(), key=lambda kv: -max(kv[1])):
        v = np.array(vals, float)
        lines.append(f"| `{ph}` | `{sg}` | {len(v)} | {np.median(v):.1f} | {np.percentile(v, 90):.1f} | {v.max():.1f} |")

    lines.extend(["", f"## Every call >= 300 ms ({len(over300)} total, sorted slowest first)", ""])
    if not over300:
        lines.append("- None.")
    else:
        lines.append("| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) | notes |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for s in sorted(over300, key=lambda r: -r["client_ms"])[:60]:
            sub_s = ", ".join(f"{k}={v}" for k, v in sorted((s.get("sub") or {}).items()))
            lines.append(
                f"| `{s['task']}` | {s['seed']} | {s['step']} | {s['client_ms']:.1f} | {s['inner_ms']:.1f} | "
                f"`{s['phase_before']}->{s['phase_after']}` | `{s['stage_before']}->{s['stage_after']}` | {sub_s} | {s.get('notes', '')[:80]} |"
            )

    lines.extend(["", "## Top 20 slowest calls overall", "", "| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) |", "|---|---|---|---|---|---|---|---|"])
    for s in sorted(slow, key=lambda r: -r["client_ms"])[:20]:
        sub_s = ", ".join(f"{k}={v}" for k, v in sorted((s.get("sub") or {}).items()))
        lines.append(
            f"| `{s['task']}` | {s['seed']} | {s['step']} | {s['client_ms']:.1f} | {s['inner_ms']:.1f} | "
            f"`{s['phase_before']}->{s['phase_after']}` | `{s['stage_before']}->{s['stage_after']}` | {sub_s} |"
        )
    if tfails:
        lines.extend(["", "## Transport failures", ""])
        for e in tfails:
            lines.append(f"- `{e['task']}` seed {e['seed']}: {e['transport_failure']}")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    for k in ("engine", "runner", "runtime_site", "policy", "weights", "matrix", "out"):
        r.add_argument(f"--{k.replace('_', '-')}", dest=k, required=True)
    r.add_argument("--seeds", default="0:2")
    r.add_argument("--shard", default="0/1")
    r.add_argument("--tasks", default="")
    r.add_argument("--device", default="cpu")
    r.add_argument("--slow-ms", type=float, default=50.0)
    r.add_argument("--fast-hold", action="store_true")
    p = sub.add_parser("report")
    p.add_argument("out")
    a = ap.parse_args()
    if a.cmd == "report":
        txt = report(Path(a.out))
        (Path(a.out) / "timeout_summary.md").write_text(txt)
        print(txt)
        return
    run_shard(a)


if __name__ == "__main__":
    main()
