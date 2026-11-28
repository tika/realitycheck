"""The organisers' engine for the coverage matrix (runs inside the Modal container).

  python tools/coverage_engine.py <scene_log.jsonl> <eval_dir> -- <rc_engine args>

tools/domain_sweep_engine.py's patches (no overrides here: every episode is the plain profile draw) log each
episode's realised scene (instruction played, start pose and xy of every part, fixture offset, clutter count) to
<scene_log.jsonl>. On top, every TabletopEnv.evaluate() result of the episode is summarised to
<eval_dir>/<task>__<seed>.json whenever it changes, so the last file state is the episode's final evaluation:
per goal pose_ok / released / at_rest / wrong seat / met / distance, decoy and order violations, goals counted.
Nothing in the engine's behaviour changes.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_args = sys.argv[1:]
SCENE_LOG, EVAL_DIR = _args[0], _args[1]
_rest = _args[_args.index("--"):] if "--" in _args else []
_ovr = os.path.join(EVAL_DIR, "_no_overrides.json")
os.makedirs(EVAL_DIR, exist_ok=True)
with open(_ovr, "w") as fh:
    fh.write("{}")
sys.argv = [sys.argv[0], _ovr, SCENE_LOG, *_rest]   # the argv domain_sweep_engine reads at import
sys.path.insert(0, HERE)
import domain_sweep_engine as dse  # noqa: E402  (applies its scene-log patches)

from rc_engine.tasks import tabletop  # noqa: E402

_orig_draw = tabletop.TabletopEnv._draw_episode   # already wrapped by dse
_orig_eval = tabletop.TabletopEnv.evaluate


def _draw_episode(self, seed, profile_name, room=None):
    out = _orig_draw(self, seed, profile_name, room)
    self._cov_key = f"{self.task.task_id}__{int(seed)}"
    self._cov_last = None
    return out


def _summary(ev) -> dict:
    goals = []
    for g in ev.goals:
        goals.append({"part": g.goal.part, "seat": g.goal.seat, "on": g.goal.on, "pose": g.goal.pose,
                      "pose_ok": bool(g.pose_ok), "released": bool(g.released), "at_rest": bool(g.at_rest),
                      "wrong": g.wrong_seat, "met": bool(g.met), "dist_mm": round(1000 * float(g.distance), 1),
                      "doneness": round(float(g.doneness), 3), "quality": round(float(g.quality), 3)})
    return {"goals": goals, "decoys_clear": bool(ev.decoys_clear), "order_ok": bool(ev.order_ok),
            "success_now": bool(ev.success_now), "counted": int(ev.counted), "doneness": round(float(ev.doneness), 3),
            "violations": list(ev.violations)}


def evaluate(self):
    ev = _orig_eval(self)
    try:
        key = getattr(self, "_cov_key", None)
        if key:
            s = _summary(ev)
            if s != getattr(self, "_cov_last", None):
                self._cov_last = s
                s = dict(s, step=int(getattr(self, "step_count", -1)))
                tmp = os.path.join(EVAL_DIR, key + ".tmp")
                with open(tmp, "w") as fh:
                    json.dump(s, fh)
                os.replace(tmp, os.path.join(EVAL_DIR, key + ".json"))
    except Exception as exc:  # logging must never break an episode
        print("[coverage] eval log failed:", exc, flush=True)
    return ev


tabletop.TabletopEnv._draw_episode = _draw_episode
tabletop.TabletopEnv.evaluate = evaluate

if __name__ == "__main__":
    from rc_engine.__main__ import main
    main(dse.ENGINE_ARGS)
