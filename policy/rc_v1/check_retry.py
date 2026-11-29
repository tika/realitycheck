"""Check, retry, never decline: rc_v1 hooks that turn some zeros into points.

The engine ends an episode the moment its task is solved, so when rc_v1 has run every goal and is still being
asked to act, something did not land. Instead of holding to the step limit:

C1 check and retry (RC_CHECK_RETRY=1, on): after the last goal (and after every retry) the arm goes back to the
   home look pose and looks again with all cameras (the wrist camera is exact there). Each goal whose part is
   seen again lying on the table (off the fixture block, off the tray: a seated part or one in the tray is
   left alone), of the same part id as the one it worked on and near where it was picked or near its seat
   (so never a decoy), is run once more from that new estimate, with the usual look branches: the part's rest
   pose is re-classified where it now lies (a leaning bolt that fell is now lying: the lying plans), and the
   M16 wrist re-look over the bolt is allowed again. At most RETRY_MAX retries per goal, and only with the
   steps that goal kind needs from the home pose still left (RETRY_STEPS), so a retry does not run into 1200.
C2 never decline (RC_NEVER_DECLINE=1, on): a bolt rc_v1 would decline is laid flat on the table instead, with
   Keanu's proven tray grasps (bs.plan_standing_bolt / plan_leaning_bolt, released tilted so it falls over),
   beside the fixture: a standing M16 for a bore (insert_plan: "standing insertion requires tipping and
   reacquiring the bolt") and a leaning bolt for a stand-in-the-tray goal (hidden_stand: "a leaning bolt needs a
   lay-flat and re-pick"). C1 then finds it lying and runs the goal's lying plan. Once per goal.

Only the plain rc_v1 class (the router's rc_v1 delegate) takes these paths; its subclasses (the stack and pocket
specialists) keep their behaviour unless RC_CHECK_SUBCLASS=1.
"""
from __future__ import annotations

import os

import numpy as np

from . import bolt_strategies as bs
from .geometry import CELL, fixture_to_world, keypoint_local3, seat_local
from .perception import decode_jpeg, nominal_cameras
from .strategy import Stage

CHECK = os.environ.get("RC_CHECK_RETRY", "1") == "1"
NEVER_DECLINE = os.environ.get("RC_NEVER_DECLINE", "1") == "1"
SUBCLASS = os.environ.get("RC_CHECK_SUBCLASS", "0") == "1"
RETRY_MAX = int(os.environ.get("RC_RETRY_MAX", "2"))
MID = os.environ.get("RC_CHECK_MID", "0") == "1"   # ordered tasks: check a goal before the next one starts (off:
# pair_30_36_nb 0:8 public 8 -> 7 completions with it, no retry fired; ordered goal-0 failures are rare)
EPISODE_STEPS = 1200
HOME_STEPS = 60          # a usual return to the home look pose (its stage allows 220)
# Steps a goal's plan needs from the home look pose (successful first attempts, Modal practice 0:8: insertion
# 250-420, large nut 250-330, tray and stand 150-330), with room for the success hold.
RETRY_STEPS = {"hole": 380, "pocket": 340, "tray": 260, "stand": 340}
NEAR_ATTEMPT = 0.10      # metres: the part seen again this close to where it was picked (or laid down) ...
NEAR_SEAT = 0.30         # ... or this close to its seat is the same part
BLOCKED_MOVE = 0.03      # a pick that stopped on the way (timeout) is retried only if its part moved this far
RELEASE_ON_ABORT = os.environ.get("RC_RELEASE_ON_ABORT", "1") == "1"
OVER_BORE_STAGES = ("insert", "bore-desc", "bore-align", "bore-approach")   # stages that hold the bolt over its bore
LIFT_UP, LIFT_MIN_Z, LIFT_STEPS = 0.06, 0.20, 30   # before the check's home move: up 6 cm (to z >= 0.20), 30 steps
FOOT_MARGIN = 0.02       # metres outside the block footprint: on the table
TRAY_MARGIN = 0.01
DROP_OUT = 0.09          # C2: lay a leaning bolt down this far out from the block face it leans on
DROP_CLEAR = 0.07        # C2: the laid bolt's middle at least this far outside the block footprint
NO_LEAN_LAY = ("bolt_m16x50",)
REACH = (0.33, 0.84)     # C2: drop spots between these distances from the base, x below 0.86


def plain(pol) -> bool:
    """The plain rc_v1 class (the router's rc_v1 delegate), or any subclass with RC_CHECK_SUBCLASS=1."""
    return SUBCLASS or type(pol).__name__ == "NataliePolicyV1"


def enabled(pol) -> bool:
    return CHECK and plain(pol)


def _state(st):
    if not hasattr(st, "cr_retries"):
        st.cr_retries, st.cr_attempt_xy, st.cr_attempt_pid, st.cr_laid = {}, {}, {}, {}
        st.cr_retrying, st.cr_lay_pending, st.cr_checks, st.cr_log, st.cr_resume = False, None, 0, [], None
        st.cr_mark, st.cr_blocked = 0, {}
    return st


def steps_left(st) -> int:
    return EPISODE_STEPS - int(getattr(st, "step_now", 0))


def kind_of(goal: dict) -> str | None:
    """The goal kinds a retry can run (washer-on-bolt and bolt-through-washer goals are left alone)."""
    if goal.get("on"):
        return None
    if goal.get("pose") == "standing":
        return "stand" if goal["shape"] == "bolt" and goal["seat"] == "tray" else None
    if goal["seat"] == "tray":
        return "tray"
    if goal["seat"] == "hole" and goal["shape"] == "bolt":
        return "hole"
    if goal["seat"] == "pocket" and goal["shape"] == "nut":
        return "pocket"
    return None


def off_fixture(fixture, xy) -> bool:
    """On the table: outside the block footprint and outside the tray (natalie/survey-layer's rule)."""
    x, y, yaw = fixture
    c, s = np.cos(-yaw), np.sin(-yaw)
    d = np.asarray(xy, float)[:2] - [x, y]
    local = np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]])
    hx, hy = CELL["half_footprint"]
    if abs(local[0]) <= hx + FOOT_MARGIN and abs(local[1]) <= hy + FOOT_MARGIN:
        return False
    tray = CELL["seats_nominal_world"]["tray"]
    nyaw = CELL["fixture_nominal"]["yaw"]
    half = np.abs(np.array([[np.cos(-nyaw), -np.sin(-nyaw)], [np.sin(-nyaw), np.cos(-nyaw)]])) @ np.asarray(tray["half"], float)
    t = seat_local("tray")
    return not (abs(local[0] - t[0]) <= half[0] + TRAY_MARGIN and abs(local[1] - t[1]) <= half[1] + TRAY_MARGIN)


def _footprint_gap(fixture, xy) -> float:
    """Distance (metres) from xy to the block footprint's outline, 0 inside it."""
    x, y, yaw = fixture
    c, s = np.cos(-yaw), np.sin(-yaw)
    d = np.asarray(xy, float)[:2] - [x, y]
    local = np.abs(np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]]))
    out = np.maximum(local - np.asarray(CELL["half_footprint"], float), 0.0)
    return float(np.linalg.norm(out))


def _seat_xy(pol, st, goal: dict, part_id: str):
    from .policy import goal_seat   # local: policy imports this module
    name = "tray" if goal["seat"] == "tray" else goal_seat(goal, part_id)
    if name is None:
        return None
    return np.asarray(fixture_to_world(keypoint_local3(name), *st.fixture), float)[:2]


# ---------------------------------------------------------------------------------------------- C1 hooks
def take_over(pol, st) -> bool:
    """Called by _next_goal before it moves on. True when check-retry took the episode over (phase set)."""
    if not enabled(pol) or not st.goals:
        return False
    _state(st)
    gi = st.gi
    moved = st.phase in ("place", "pick")
    log = st.mover.log[st.cr_mark:] if st.mover is not None else []
    st.cr_mark = len(st.mover.log) if st.mover is not None else 0
    aborted = bool(log) and log[-1].get("end") == "timeout"      # a "reached" stage timed out: the plan stopped
    closed = any("close" in str(e.get("stage", "")) for e in log)
    if st.target is not None and moved:    # the goal moved (or tried to move) its part
        laid = st.cr_lay_pending == gi
        st.cr_attempt_xy[gi] = np.asarray(st.cr_laid[gi] if laid else st.target.xy, float)[:2]
        st.cr_attempt_pid[gi] = st.target.part_id
        if aborted and not closed:     # stopped on the way to the part (blocked): the same pick would block again
            st.cr_blocked[gi] = True
    st.cr_lay_pending = None
    last = gi + 1 >= len(st.goals)
    if moved and aborted and closed and (last or st.cr_retrying):
        # The plan stopped after the fingers closed: the part may still be in the hand. (A goal that is not the last
        # goes on to the next goal as before.) Over its own bore (an insertion stage), let go there and look again:
        # it may drop in, and if it falls to the table the check finds it. Elsewhere, going home would carry it away
        # from its seat (bore_16 7: partial credit 2.7 -> 0.8): hold there as before.
        stage = str(log[-1].get("stage", ""))
        goal = st.goals[gi]
        st.cr_retrying = False
        if (RELEASE_ON_ABORT and kind_of(goal) == "hole" and stage.startswith(OVER_BORE_STAGES)
                and steps_left(st) >= 60):
            st.notes.append(f"check: goal {gi} stopped at {stage} over its bore with the bolt in hand: letting go there")
            st.mover.load([Stage("check-release", _here, _same, 1.0, 20, "count")] + _lift_then_home(pol))
            st.phase = "check_home"
            return True
        st.notes.append(f"check: goal {gi} stopped at {stage} after the grasp; holding as before")
        st.gi = len(st.goals) - 1
        st.phase = "hold"
        return True
    if not st.cr_retrying:
        if last:
            st.cr_resume = None
        elif MID and moved and any(g.get("ordered") for g in st.goals):
            # An ordered task ("..., then ..."): a goal met after a later one never counts, so a goal that did not
            # land is run again before the next one starts. The arm goes home for the next look anyway.
            st.cr_resume = gi + 1
        else:
            return False
    st.cr_retrying = False
    upto = st.cr_resume if st.cr_resume is not None else len(st.goals)
    if steps_left(st) < HOME_STEPS + min(RETRY_STEPS.values()) or not _any_left(st, upto):
        if st.cr_resume is not None:   # no room or nothing left to retry: on to the next goal as usual
            st.gi, st.cr_resume = st.cr_resume - 1, None
            return False
        st.notes.append(f"check: no retry ({steps_left(st)} steps left)")
        st.gi = len(st.goals) - 1
        st.phase = "hold"
        return True
    st.mover.load(_lift_then_home(pol))
    st.phase = "check_home"
    return True


def _here(kin, q, log):
    kin.set_joints(q)
    return kin.grip_point(1.0)


def _same(kin, q, log):
    kin.set_joints(q)
    return kin.rotation()


def _lift_then_home(pol) -> list:
    """Straight up first (open fingers off whatever they just let go of), then the home look pose. The plain home move
    from a low release dragged a pocketed nut out of its seat (bolt_and_nut_to_fixture 906: 7.5 -> 2.1)."""
    def up(kin, q, log):
        kin.set_joints(q)
        here = kin.grip_point(1.0)
        return np.r_[here[:2], max(float(here[2]) + LIFT_UP, LIFT_MIN_Z)]

    def same(kin, q, log):
        kin.set_joints(q)
        return kin.rotation()

    return [Stage("check-up", up, same, 1.0, LIFT_STEPS, "count"),
            Stage("home", pol.home_point, pol.home_rot, 1.0, 220, "reached")]


def _any_left(st, upto: int) -> bool:
    return any(st.cr_retries.get(i, 0) < RETRY_MAX and kind_of(g) is not None for i, g in enumerate(st.goals[:upto]))


def step(pol, st, obs, q, opening) -> dict:
    """Phase "check_home": back to the home look pose, then the check look (one call)."""
    a = st.mover.action(q, opening, st.q_cmd)
    if a is not None:
        return pol._out(a)
    st.cr_checks += 1
    pick, resume = None, st.cr_resume
    try:
        pick = _check_look(pol, st, obs, q, resume if resume is not None else len(st.goals))
    except Exception as exc:   # the check is a bonus: never let it cost the episode
        st.notes.append(f"check: look failed ({type(exc).__name__}: {exc})")
    if pick is None:
        if resume is not None:     # every earlier goal looks done: the next goal, from this home look pose
            st.gi, st.cr_resume, st.phase = resume, None, "look"
            return pol._hold()     # its look on the next call, with a call's whole time budget
        st.gi = len(st.goals) - 1
        st.phase = "hold"
        return pol._hold()
    i, est, why = pick
    st.cr_retries[i] = st.cr_retries.get(i, 0) + 1
    st.cr_log.append({"goal": i, "step": int(getattr(st, "step_now", 0)), "part": est.part_id, "why": why})
    st.notes.append(f"check: retry {st.cr_retries[i]} of goal {i} ({est.part_id} {why}; {steps_left(st)} steps left)")
    st.gi, st.target, st.keep_target, st.cr_retrying = i, est, True, True
    st.bolt_relook_goal = None        # the M16 wrist re-look over the bolt may run again
    if getattr(st, "nut_laid_goal", None) == i:
        st.nut_laid_goal = None       # and the large-nut edge check
    st.phase = "look"
    return pol._hold()                # the retry's look on the next call, with a call's whole time budget


def _check_look(pol, st, obs, q, upto: int):
    """(goal index, part estimate, reason) of the first goal before `upto` to run again, or None."""
    if st.fixture is None or not obs.get("images"):
        return None
    views = {k: decode_jpeg(v) for k, v in obs["images"].items()}
    nominal = nominal_cameras(pol.kin.wrist_camera(q))
    kps = {c: pol.perc.detect_seats(img) for c, img in views.items()}
    cams = pol.perc.calibrate_sides(kps, st.fixture, nominal)
    if st.right_camera is not None:
        cams["right"] = st.right_camera
    left = steps_left(st)
    for i, goal in enumerate(st.goals[:upto]):
        kind = kind_of(goal)
        if kind is None or st.cr_retries.get(i, 0) >= RETRY_MAX:
            continue
        attempted = i in st.cr_attempt_xy
        if not attempted and i <= st.gi and getattr(st, "cr_declined", {}).get(i):
            continue                      # declined before any motion: the same plan would decline again
        if left < RETRY_STEPS[kind]:
            st.notes.append(f"check: goal {i} not retried ({left} steps left, {kind} needs {RETRY_STEPS[kind]})")
            continue
        est = pol._choose(goal, views, cams, st.fixture)
        if est is None:
            st.notes.append(f"check: goal {i}: its part not seen off its seat")
            continue
        if not off_fixture(st.fixture, est.xy):
            st.notes.append(f"check: goal {i}: {est.part_id} seen on the block or in the tray, left alone")
            continue
        pid = st.cr_attempt_pid.get(i)
        if pid is not None and est.part_id != pid:
            st.notes.append(f"check: goal {i}: {est.part_id} seen, but the goal moved {pid}: not retried")
            continue
        seat = _seat_xy(pol, st, goal, est.part_id)
        d_seat = float(np.linalg.norm(est.xy - seat)) if seat is not None else np.inf
        if attempted:
            d_try = float(np.linalg.norm(est.xy - st.cr_attempt_xy[i]))
            if st.cr_blocked.get(i) and d_try < BLOCKED_MOVE:
                st.notes.append(f"check: goal {i}: its pick was blocked on the way and {est.part_id} has not moved "
                                f"({d_try * 1000:.0f} mm): not retried")
                continue
            if d_try > NEAR_ATTEMPT and d_seat > NEAR_SEAT:
                st.notes.append(f"check: goal {i}: {est.part_id} {d_try * 1000:.0f} mm from the attempt, "
                                f"{d_seat * 1000:.0f} mm from the seat: not the same part")
                continue
            why = f"on the table {d_try * 1000:.0f} mm from where it was picked, {d_seat * 1000:.0f} mm from its seat"
        else:
            why = f"not attempted before (look failed), {d_seat * 1000:.0f} mm from its seat"
        return i, est, why
    return None


def declined(st) -> None:
    """Mark the current goal as declined before any motion (its plan raised)."""
    _state(st)
    if not hasattr(st, "cr_declined"):
        st.cr_declined = {}
    st.cr_declined[st.gi] = True


# ---------------------------------------------------------------------------------------------- C2
def lay_down(pol, st, q, tgt, why: str):
    """Stages that pick a bolt rc_v1 would decline and lay it flat on the table beside the fixture, or None."""
    if not (NEVER_DECLINE and plain(pol)) or st.fixture is None or tgt is None:
        return None
    _state(st)
    pose = getattr(tgt, "pose", None)
    if st.gi in st.cr_laid or pose not in (bs.STANDING, bs.LEANING) or tgt.part_id not in bs.DRAWINGS:
        return None
    if pose == bs.LEANING and tgt.part_id in NO_LEAN_LAY:
        return None   # the leaning grasp's descent on a short M16 met the block: 233-268 N (stand_16 0, 7)
    if steps_left(st) < 300 + HOME_STEPS + RETRY_STEPS["hole"] // 2:
        return None
    plan = bs.plan_standing_bolt if pose == bs.STANDING else bs.plan_leaning_bolt
    for drop in _drop_spots(st, tgt):
        try:
            stages = plan(pol.kin, q, tgt, np.r_[drop, 0.0], st.fixture, feel=False)
        except (ValueError, KeyError, TypeError) as exc:
            st.notes.append(f"goal {st.gi}: lay-down at ({drop[0]:.2f}, {drop[1]:.2f}) not planned ({exc})")
            continue
        st.cr_laid[st.gi] = drop
        st.cr_lay_pending = st.gi
        st.notes.append(f"goal {st.gi}: never-decline: {why}; laying the {pose} {tgt.part_id} flat at "
                        f"({drop[0]:.2f}, {drop[1]:.2f}) for a retry")
        return stages
    return None


def _drop_spots(st, tgt) -> list:
    """Table spots for the laid bolt's middle: out from the block face for a leaning bolt, where it stands for a
    standing one; pushed out of the footprint, kept within reach."""
    x, y, yaw = st.fixture
    face = np.array([np.cos(yaw), np.sin(yaw)])           # the fixture's +x face, the one bolts lean on
    along = bs.tray_axis_of(st.fixture)
    xy = np.asarray(tgt.xy, float)[:2]
    centre = np.array([x, y])
    if getattr(tgt, "pose", None) == bs.LEANING:
        base = xy + DROP_OUT * face
    else:
        base = xy.copy()
    out = []
    for shift in (0.0, 0.06, -0.06, 0.12, -0.12):
        p = base + shift * along
        for _ in range(12):                               # push out of the footprint, away from its middle
            if _footprint_gap(st.fixture, p) >= DROP_CLEAR and off_fixture(st.fixture, p):
                break
            radial = p - centre
            p = p + 0.02 * radial / max(np.linalg.norm(radial), 1e-6)
        r = float(np.linalg.norm(p))
        if (_footprint_gap(st.fixture, p) >= DROP_CLEAR and off_fixture(st.fixture, p)
                and REACH[0] <= r <= REACH[1] and p[0] <= 0.86 and -0.50 <= p[1] <= 0.36):
            out.append(p)
    return out[:3]


# ---------------------------------------------------------------------------------------------- C2: no fixture
FIXTURE_FALLBACK = os.environ.get("RC_FIXTURE_FALLBACK", "1") == "1"
FALLBACK_CONFS = (0.3, 0.15)   # keypoint confidences tried when none reaches the look's 0.5
FALLBACK_IOU = 0.85            # the wrist-view silhouette must confirm the pose this well (the refiner's own bar)
FALLBACK_BOX_CONF = 0.05       # the fixture box confidence the second try accepts (the look's detector: 0.25)


def _wrist_iou(refiner, rgb, cam, pose) -> float:
    from .fixture_refine import _observe, _project
    projected = _project(refiner.boxes, cam, pose)
    mask = _observe(rgb, projected)
    return 0.0 if mask is None else float(mask.iou(projected))


def fixture_fallback(pol, st, views, nominal, kps):
    """C2: the look found no fixture (fewer than 3 keypoints at 0.5): the keypoints at lower confidence (also from a
    fixture box found at FALLBACK_BOX_CONF, under the detector's 0.25), each pose refined on the exact wrist view and
    kept only when the block's cyan silhouette confirms it (IoU >= 0.85, the refiner's own bar)."""
    if not (NEVER_DECLINE and FIXTURE_FALLBACK) or getattr(pol, "fixture_refiner", None) is None:
        return None   # every rc_v1-based policy (stack's lean_stack too): without a fixture the episode scores 0
    rgb, cam = views.get("wrist"), nominal.get("wrist")
    if rgb is None or cam is None:
        return None
    best, seen = None, {}
    sets = [("box 0.25", kps)]
    try:
        sets.append((f"box {FALLBACK_BOX_CONF}", {c: pol.perc.detect_seats(img, conf=FALLBACK_BOX_CONF)
                                                 for c, img in views.items()}))
    except Exception as exc:
        st.notes.append(f"fixture fallback: low-confidence seat detection failed ({type(exc).__name__}: {exc})")
    for label, kp_set in sets:
        seen[label] = {c: (0 if k is None else int((k[:, 2] >= FALLBACK_CONFS[-1]).sum())) for c, k in kp_set.items()}
        for conf in FALLBACK_CONFS:
            try:
                pose = pol.perc.fixture_pose(views, nominal, min_conf=conf, keypoints=kp_set)
                if pose is None:
                    continue
                fitted = pol.fixture_refiner.fit_pose(rgb, cam, pose)
                iou = _wrist_iou(pol.fixture_refiner, rgb, cam, fitted)
            except Exception as exc:   # a fallback only
                st.notes.append(f"fixture fallback ({label}, keypoint conf {conf}) failed ({type(exc).__name__}: {exc})")
                continue
            st.notes.append(f"fixture fallback ({label}, keypoint conf {conf}): pose ({pose[0]:.3f}, {pose[1]:.3f}, "
                            f"{np.degrees(pose[2]):.1f} deg), wrist silhouette IoU {iou:.2f}")
            if iou >= FALLBACK_IOU and (best is None or iou > best[0]):
                best = (iou, fitted)
        if best is not None:
            break
    if best is None:
        st.notes.append(f"fixture fallback: no confirmed pose (keypoints at >= {FALLBACK_CONFS[-1]} per view: {seen})")
        return None
    return tuple(float(v) for v in best[1])
