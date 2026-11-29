"""The organisers' engine with a per-step ground-truth log of the goal parts (runs inside the Modal container).

  python tools/fixprec_engine.py <truth_dir> -- <rc_engine args>

Nothing in the engine's behaviour changes. Every TabletopEnv.evaluate() call (one per control step) appends one
line to <truth_dir>/<task>__<seed>.jsonl: the step, every goal part's true position (mm) and yaw, and the goal's
toleranced measurements (label, err, tol) when its untoleranced tests pass. The first line of an episode holds
the true seat centres (mm). Used by tools/fixprec_modal.py to split a placement error into seat perception,
in-hand offset and release motion.
"""
from __future__ import annotations

import json
import math
import os
import sys

_args = sys.argv[1:]
TRUTH_DIR = _args[0]
ENGINE_ARGS = _args[_args.index("--") + 1:] if "--" in _args else []
os.makedirs(TRUTH_DIR, exist_ok=True)

from rc_engine.tasks import tabletop  # noqa: E402

_orig_draw = tabletop.TabletopEnv._draw_episode
_orig_eval = tabletop.TabletopEnv.evaluate


def _mm(v) -> list:
    return [round(1000.0 * float(x), 2) for x in v]


def _draw_episode(self, seed, profile_name, room=None):
    out = _orig_draw(self, seed, profile_name, room)
    try:
        self._fp_path = os.path.join(TRUTH_DIR, f"{self.task.task_id}__{int(seed)}.jsonl")
        self._fp_seats_done = False
        seats = {}
        for name, s in self.seats.items():
            try:
                seats[name] = _mm(s.xy)
            except Exception:  # noqa: BLE001
                pass
        with open(self._fp_path, "w") as fh:
            fh.write(json.dumps({"seats": seats, "profile": str(profile_name)}) + "\n")
    except Exception as exc:  # noqa: BLE001
        print("[fixprec] draw log failed:", exc, flush=True)
        self._fp_path = None
    return out


def evaluate(self):
    ev = _orig_eval(self)
    path = getattr(self, "_fp_path", None)
    if path:
        try:
            line = {"t": int(getattr(self, "step_count", -1)), "g": []}
            # the seats of the episode's drawn fixture pose (not yet set when _draw_episode returns)
            line["seats"] = {k: _mm(s.xy) for k, s in self.seats.items() if hasattr(s, "xy")}
            for g in ev.goals:
                pos, rot = self.part_pose(g.goal.part)
                rec = {"p": g.goal.part, "s": g.goal.seat, "xyz": _mm(pos),
                       "yaw": round(math.degrees(math.atan2(float(rot[1, 0]), float(rot[0, 0]))), 2),
                       "met": bool(g.met), "q": round(float(g.quality), 3),
                       "R": [round(float(x), 4) for x in rot.ravel()]}
                try:
                    ms = self.goal_measures(g.goal)
                except Exception:  # noqa: BLE001
                    ms = None
                if ms:
                    rec["m"] = [[m.label, round(1000.0 * m.err, 3) if "tilt" not in m.label and "alignment" not in m.label
                                 else round(math.degrees(m.err), 3),
                                 round(1000.0 * m.tol, 3) if "tilt" not in m.label and "alignment" not in m.label
                                 else round(math.degrees(m.tol), 3)] for m in ms]
                if g.goal.part in self._parts and self._parts[g.goal.part].part.shape == "bolt":
                    try:
                        pts = self.bolt_points(g.goal.part)
                        rec["tip"] = _mm(pts["tip"])
                        rec["uh"] = _mm(pts["under_head"])
                    except Exception:  # noqa: BLE001
                        pass
                line["g"].append(rec)
            line["succ"] = bool(ev.success_now)
            with open(path, "a") as fh:
                fh.write(json.dumps(line) + "\n")
        except Exception as exc:  # noqa: BLE001  logging must never break an episode
            print("[fixprec] eval log failed:", exc, flush=True)
    return ev


tabletop.TabletopEnv._draw_episode = _draw_episode
tabletop.TabletopEnv.evaluate = evaluate

if __name__ == "__main__":
    from rc_engine.__main__ import main
    main(ENGINE_ARGS)
