"""Side-camera calibration check: how far the policy look's right camera (PnP on fixture keypoints) and the nominal camera put
a part when casting its TRUE pixel back onto its true height. Paths: AUDIT_CACHE holds pack/, policy-956857e-fbv3/, weights-9f4e585/, matrix_pr20.py."""
import sys, types
from pathlib import Path
import numpy as np
sys.path.insert(0, "/Users/keanu/hackathons/keanudevin-detection-audit/experiments/detection_audit")
import audit
C = Path(__import__("os").environ.get("AUDIT_CACHE", "/Users/keanu/.cache/keanudevin-audit"))
a = types.SimpleNamespace(engine=str(C / "pack/reality-check-practice/engine"), policy=str(C / "policy-956857e-fbv3"),
                          weights=str(C / "weights-9f4e585"), out="/tmp", device="cpu", classical="", classical_flags="keep")
A = audit.Auditor(a)
from policy.rc_v1.perception import nominal_cameras
mt = audit.load_matrix(str(C / "matrix_pr20.py"))
rows = []
for task in ("bolt_to_tray", "bolt_and_nut_to_fixture", "tray_16_lying", "pocket_24", "pair_16_24_any", "stand_24"):
    env = A.tabletop.TabletopEnv(task) if task in audit.PUBLIC else A.tabletop.TabletopEnv(A.tabletop.TableTask.from_json(mt[task], default_visibility="public"))
    for seed in range(10):
        obs = env.reset(seed)
        b64 = A.encode(obs.images, 90)
        views = {c: A.decode(b64[c]) for c in audit.CAMERAS}
        fixture, cams = A.look_context(obs, views)
        nominal = nominal_cameras(A.policy.kin.wrist_camera(np.asarray(obs.joint_pos, float)))
        cid = env.model.camera("right").id
        true_pos = env.data.cam_xpos[cid]
        cal, nom = cams["right"], nominal["right"]
        calibrated = not np.allclose(np.asarray(cal.pos), np.asarray(nom.pos))
        # ground error of the camera: where a table point 0.7 m out projects, true vs calibrated, via a ray cast
        fx = env.fixture_pose
        fe = None if fixture is None else 1000 * float(np.hypot(fixture[0] - fx.x, fixture[1] - fx.y))
        rows.append((task, seed, calibrated, 1000 * float(np.linalg.norm(np.asarray(cal.pos) - true_pos)),
                     1000 * float(np.linalg.norm(np.asarray(nom.pos) - true_pos)), fe))
    env.close()
cal = [r for r in rows if r[2]]
print(f"scenes {len(rows)}, right camera calibrated in {len(cal)}")
print("camera position error mm, calibrated scenes: median %.1f p90 %.1f; nominal (same scenes): median %.1f" % (
    np.median([r[3] for r in cal]) if cal else float('nan'), np.percentile([r[3] for r in cal], 90) if cal else float('nan'),
    np.median([r[4] for r in cal]) if cal else float('nan')))
fe = [r[5] for r in rows if r[5] is not None]
print("fixture xy error mm: median %.1f p90 %.1f (n=%d, failed %d)" % (np.median(fe), np.percentile(fe, 90), len(fe), len(rows) - len(fe)))
for r in rows[:12]: print(r)

# Ground error at the parts: project each task part's true centre of mass with the TRUE right camera, cast that
# pixel back through the policy's camera (calibrated, and nominal) onto the plane at the part's true height.
errs = {"calibrated": [], "nominal": []}
for task in ("bolt_to_tray", "bolt_and_nut_to_fixture", "tray_16_lying", "pocket_24", "pair_16_24_any", "stand_24"):
    env = A.tabletop.TabletopEnv(task) if task in audit.PUBLIC else A.tabletop.TabletopEnv(A.tabletop.TableTask.from_json(mt[task], default_visibility="public"))
    for seed in range(10):
        obs = env.reset(seed)
        b64 = A.encode(obs.images, 90)
        views = {c: A.decode(b64[c]) for c in audit.CAMERAS}
        fixture, cams = A.look_context(obs, views)
        nominal = nominal_cameras(A.policy.kin.wrist_camera(np.asarray(obs.joint_pos, float)))
        if np.allclose(np.asarray(cams["right"].pos), np.asarray(nominal["right"].pos)):
            continue
        for tp in env.task.parts:
            com = env.data.xipos[env.part_body[tp.name]].copy()
            u, v = audit.project(env, "right", com)
            if not (0 <= u < 640 and 0 <= v < 360):
                continue
            for k, cam in (("calibrated", cams["right"]), ("nominal", nominal["right"])):
                p = cam.to_plane((u, v), float(com[2]))
                if p is not None:
                    errs[k].append(1000 * float(np.linalg.norm(np.asarray(p)[:2] - com[:2])))
    env.close()
for k, v in errs.items():
    print(f"ground error at the parts, {k} right camera: median {np.median(v):.1f} mm, p90 {np.percentile(v, 90):.1f} mm (n={len(v)})")
