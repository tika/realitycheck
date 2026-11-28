"""Side-camera calibration variants, measured as ground error at the parts on the audit scenes.

  MUJOCO_GL=cgl VENV/bin/python calibration_variants.py --engine PACK/engine --policy POLICY_ROOT \
      --weights SNAPSHOT --matrix matrix.py --out OUT [--seeds 0:10] [--shard 0/2]
  VENV/bin/python calibration_variants.py --report OUT

Per scene, exactly as the policy's look: decode the three policy frames, detect the fixture keypoints in
every view, fit the fixture pose (wrist first). Then each variant turns the side camera's keypoints (conf
>= 0.5, 3D positions from that fixture pose) into a camera pose. For every task part whose centre of mass is
in the frame, its TRUE pixel is cast back through the variant's camera onto its true height; the distance to
the true centre of mass is the ground error a perfect detector would still make.

Variants: nominal (cell.json pose, no solve); pnp (the policy's calibrate_sides: free 6-DoF solvePnP from
the nominal guess, kept if RMS <= 6 px with >= 6 points); prior (6-DoF Gauss-Newton with a Gaussian prior
on the engine's camera jitter: +-15 mm and +-1.5 deg uniform per axis, so sigma 8.7 mm and 0.87 deg, pixels
sigma 2 px); prior_px3 / _px4 / _px6 / _px8 (the same with pixel sigma 3, 4, 6, 8 px); rot_only (position kept nominal, rotation solved);
pnp_true_fixture (diagnostic: pnp with the true fixture pose).
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import types
from collections import defaultdict
from pathlib import Path

import numpy as np

import audit

SIGMA_POS = 0.015 / math.sqrt(3)            # uniform +-15 mm per axis (public profile camera_jitter.pos_m)
SIGMA_ROT = math.radians(1.5) / math.sqrt(3)  # uniform +-1.5 deg per axis (camera_jitter.rot_deg)
MIN_CONF = 0.5


def rodrigues(w: np.ndarray) -> np.ndarray:
    th = float(np.linalg.norm(w))
    if th < 1e-12:
        return np.eye(3)
    k = w / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def calibrate_camera_prior(Camera, points3d, pixels, guess, sigma_px=2.0, sigma_pos=SIGMA_POS, sigma_rot=SIGMA_ROT,
                           iters: int = 20):
    """MAP camera pose: reprojection error in pixels plus a Gaussian prior on the offset from `guess`.
    Returns (camera, RMS reprojection px) or None with fewer than 3 points."""
    P = np.asarray(points3d, float).reshape(-1, 3)
    uv = np.asarray(pixels, float).reshape(-1, 2)
    if len(P) < 3:
        return None
    fovy = math.degrees(2 * math.atan((guess.h / 2) / guess.f))

    def cam_of(x):
        return Camera(guess.pos + x[3:], rodrigues(x[:3]) @ guess.rot, fovy, guess.w, guess.h)

    def resid(x):
        d = cam_of(x).project(P) - uv
        d = np.where(np.isfinite(d), d, 1e3)
        return np.r_[d.ravel() / sigma_px, x[:3] / sigma_rot, x[3:] / sigma_pos]

    x = np.zeros(6)
    for _ in range(iters):
        r = resid(x)
        J = np.empty((len(r), 6))
        for j in range(6):
            dx = np.zeros(6)
            dx[j] = 1e-7
            J[:, j] = (resid(x + dx) - r) / 1e-7
        step = np.linalg.lstsq(J, -r, rcond=None)[0]
        x = x + step
        if np.linalg.norm(step) < 1e-10:
            break
    cam = cam_of(x)
    err = float(np.sqrt(np.mean(np.sum((cam.project(P) - uv) ** 2, axis=1))))
    return cam, err


def rot_err_deg(Ra, Rb) -> float:
    c = (np.trace(np.asarray(Ra).T @ np.asarray(Rb)) - 1) / 2
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


FIELDS = ["task", "seed", "camera", "variant", "calibrated", "n_kp", "rms_px", "cam_pos_err_mm", "cam_rot_err_deg",
          "part", "part_id", "ground_err_mm"]
SEAT_FIELDS = ["task", "seed", "seat", "err_mm", "err_refined_mm", "pose_refined", "right_refined", "right_refined_prior"]
SEATS = ("bore_m16", "bore_m24", "bore_m30", "hex_m24", "hex_m30", "hex_m36")


def run(a) -> None:
    A = audit.Auditor(types.SimpleNamespace(engine=a.engine, policy=a.policy, weights=a.weights, out=a.out,
                                            device="cpu", classical="", classical_flags="keep"))
    from policy.rc_v1.geometry import CELL, Camera, fixture_to_world, keypoint_local3, keypoints_world
    refiner = None
    if a.refine:  # keanucodex's fixture_refine.FixtureRefiner (keanu/perception f9e8c61), as its policy diff calls it
        import importlib.util
        spec = importlib.util.spec_from_file_location("fixture_refine", a.refine)
        mod = sys.modules["fixture_refine"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        refiner = mod.FixtureRefiner(CELL)
    from policy.rc_v1.perception import nominal_cameras
    perc = A.perc
    matrix_tasks = audit.load_matrix(a.matrix)
    order = [t for t in audit.task_order(matrix_tasks) if not t.endswith(audit.DUPLICATE_SCENES)]
    k, n = map(int, a.shard.split("/"))
    first, last = map(int, a.seeds.split(":"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"calib-{k}of{n}.csv", "w", newline="") as fh, open(out / f"seats-{k}of{n}.csv", "w", newline="") as sh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        sw = csv.DictWriter(sh, SEAT_FIELDS)
        sw.writeheader()
        for task in order[k::n]:
            env = (A.tabletop.TabletopEnv(task) if task in audit.PUBLIC else
                   A.tabletop.TabletopEnv(A.tabletop.TableTask.from_json(matrix_tasks[task], default_visibility="public")))
            try:
                for seed in range(first, last):
                    obs = env.reset(seed)
                    b64 = A.encode(obs.images, audit.JPEG_QUALITY)
                    views = {c: A.decode(b64[c]) for c in audit.CAMERAS}
                    nominal = nominal_cameras(A.policy.kin.wrist_camera(np.asarray(obs.joint_pos, float)))
                    kps = {c: perc.detect_seats(img) for c, img in views.items()}
                    fixture = perc.fixture_pose(views, nominal, keypoints=kps)
                    pnp = perc.calibrate_sides(kps, fixture, nominal)
                    fx = env.fixture_pose
                    pnp_true = perc.calibrate_sides(kps, (fx.x, fx.y, fx.yaw), nominal)
                    coms = [(tp.name, tp.part.part_id, env.data.xipos[env.part_body[tp.name]].copy())
                            for tp in env.task.parts]
                    extra = {}
                    if refiner is not None and fixture is not None:
                        fx_ref = refiner.fit_pose(views["wrist"], nominal["wrist"], fixture)
                        pnp_ref = perc.calibrate_sides(kps, fx_ref, nominal)
                        right_ref = refiner.calibrate_right(views["right"], nominal["right"], fx_ref, pnp_ref["right"])
                        prior_ref = {}
                        for cn in ("right", "left"):
                            kp = kps.get(cn)
                            res = None
                            if kp is not None:
                                ok = kp[:, 2] >= MIN_CONF
                                res = calibrate_camera_prior(Camera, keypoints_world(*fx_ref)[ok], kp[ok, :2], nominal[cn],
                                                             sigma_px=4.0)
                            prior_ref[cn] = res[0] if res else nominal[cn]
                        right_ref_prior = refiner.calibrate_right(views["right"], nominal["right"], fx_ref, prior_ref["right"])
                        extra = {"refine": {"right": right_ref, "left": pnp_ref["left"]},
                                 "prior_refined_fixture": prior_ref,
                                 "refine_prior": {"right": right_ref_prior, "left": prior_ref["left"]}}
                        true = (fx.x, fx.y, fx.yaw)
                        for seat in SEATS:
                            l3 = keypoint_local3(seat)
                            t_xy = fixture_to_world(l3, *true)[:2]
                            sw.writerow({"task": task, "seed": seed, "seat": seat,
                                         "err_mm": round(1000 * float(np.linalg.norm(fixture_to_world(l3, *fixture)[:2] - t_xy)), 3),
                                         "err_refined_mm": round(1000 * float(np.linalg.norm(fixture_to_world(l3, *fx_ref)[:2] - t_xy)), 3),
                                         "pose_refined": tuple(fx_ref) != tuple(fixture),
                                         "right_refined": right_ref is not pnp_ref["right"],
                                         "right_refined_prior": right_ref_prior is not prior_ref["right"]})
                    for cam_name in ("right", "left"):
                        cid = env.model.camera(cam_name).id
                        true_pos, true_rot = env.data.cam_xpos[cid].copy(), env.data.cam_xmat[cid].reshape(3, 3).copy()
                        kp = kps.get(cam_name)
                        P = uv = None
                        if fixture is not None and kp is not None:
                            ok = kp[:, 2] >= MIN_CONF
                            P, uv = keypoints_world(*fixture)[ok], kp[ok, :2]
                        variants = {"nominal": (nominal[cam_name], None),
                                    "pnp": (pnp[cam_name], None),
                                    "pnp_true_fixture": (pnp_true[cam_name], None)}
                        for name, kw in (("prior", {}), ("prior_px3", {"sigma_px": 3.0}), ("prior_px4", {"sigma_px": 4.0}),
                                         ("prior_px6", {"sigma_px": 6.0}), ("prior_px8", {"sigma_px": 8.0}),
                                         ("rot_only", {"sigma_pos": 1e-6, "sigma_rot": math.radians(5)})):
                            res = calibrate_camera_prior(Camera, P, uv, nominal[cam_name], **kw) if P is not None else None
                            variants[name] = (res[0], res[1]) if res else (nominal[cam_name], None)
                        for name, cams_v in extra.items():
                            variants[name] = (cams_v[cam_name], None)
                        for name, (cam, rms) in variants.items():
                            base = dict(task=task, seed=seed, camera=cam_name, variant=name,
                                        calibrated=not np.allclose(cam.pos, nominal[cam_name].pos),
                                        n_kp=0 if P is None else len(P), rms_px=None if rms is None else round(rms, 2),
                                        cam_pos_err_mm=round(1000 * float(np.linalg.norm(cam.pos - true_pos)), 2),
                                        cam_rot_err_deg=round(rot_err_deg(cam.rot, true_rot), 3))
                            for pname, pid, com in coms:
                                u, v = audit.project(env, cam_name, com)
                                if not (np.isfinite(u) and 0 <= u < 640 and 0 <= v < 360):
                                    continue
                                hit = cam.to_plane((u, v), float(com[2]))
                                if hit is None:
                                    continue
                                w.writerow({**base, "part": pname, "part_id": pid,
                                            "ground_err_mm": round(1000 * float(np.linalg.norm(hit[:2] - com[:2])), 2)})
                    fh.flush()
            finally:
                env.close()
            print(task, "done", flush=True)


def report(out: Path) -> str:
    rows = [r for f in sorted(out.glob("calib-*.csv")) for r in csv.DictReader(open(f))]
    lines = [f"# Side-camera calibration variants: {len({(r['task'], r['seed']) for r in rows})} scenes", "",
             "Ground error at the task parts: each part's TRUE pixel cast through the variant camera onto its true "
             "height, distance to its true centre of mass. Camera errors are per scene.", "",
             "| camera | variant | parts | ground median mm | ground p90 mm | scenes solved | camera centre median mm "
             "| rotation median deg |", "|---|---|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in rows:
        by[(r["camera"], r["variant"])].append(r)
    order = ("nominal", "pnp", "prior", "prior_px3", "prior_px4", "prior_px6", "prior_px8", "rot_only", "pnp_true_fixture",
             "refine", "prior_refined_fixture", "refine_prior")
    for cam in ("right", "left"):
        for var in order:
            g = by.get((cam, var), [])
            if not g:
                continue
            ge = np.array([float(r["ground_err_mm"]) for r in g])
            sc = {(r["task"], r["seed"]): r for r in g}.values()
            lines.append(f"| {cam} | {var} | {len(g)} | {np.median(ge):.1f} | {np.percentile(ge, 90):.1f} | "
                         f"{sum(r['calibrated'] == 'True' for r in sc)}/{len(sc)} | "
                         f"{np.median([float(r['cam_pos_err_mm']) for r in sc]):.1f} | "
                         f"{np.median([float(r['cam_rot_err_deg']) for r in sc]):.2f} |")
    seats = [r for f in sorted(out.glob("seats-*.csv")) for r in csv.DictReader(open(f))]
    if seats:
        lines += ["", "Fixture seats (bore mouths and pocket centres) vs the true fixture pose, mm:", ""]
        for kind in ("bore", "hex"):
            g = [r for r in seats if r["seat"].startswith(kind)]
            for col in ("err_mm", "err_refined_mm"):
                v = np.array([float(r[col]) for r in g])
                lines.append(f"- {kind} {'refined' if 'refined' in col else 'policy'}: median {np.median(v):.2f}, "
                             f"p90 {np.percentile(v, 90):.2f}, max {v.max():.2f} (n={len(v)})")
        sc = {(r["task"], r["seed"]): r for r in seats}.values()
        lines.append(f"- fixture pose changed by fit_pose in {sum(r['pose_refined'] == 'True' for r in sc)}/{len(sc)} scenes; "
                     f"right camera refined (not the fallback) in {sum(r['right_refined'] == 'True' for r in sc)}/{len(sc)}"
                     f" (with the prior as fallback: {sum(r['right_refined_prior'] == 'True' for r in sc)}/{len(sc)})")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("engine", "policy", "weights", "matrix", "out"):
        ap.add_argument(f"--{k}", default="")
    ap.add_argument("--seeds", default="0:10")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--report", default="")
    ap.add_argument("--refine", default="", help="fixture_refine.py (keanu/perception f9e8c61) to add its variants")
    a = ap.parse_args()
    if a.report:
        text = report(Path(a.report))
        (Path(a.report) / "calibration.md").write_text(text)
        print(text)
        return
    run(a)


if __name__ == "__main__":
    main()
