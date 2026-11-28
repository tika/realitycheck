"""The organisers' engine with per-seed scene overrides (domain sweep; runs inside the Modal container).

  python tools/domain_sweep_engine.py <overrides.json> <log.jsonl> -- <rc_engine args>

overrides.json: {seed: {"fixture": [dx, dy, dyaw_deg], "clutter": k, "touching": bool,
                        "camera": [pos_m, rot_deg], "light": {...profile light block...}}}
Applied on top of the mounted eval profile (tools/domain_sweep_gen.eval_profile, at the engine's caps):
  * fixture pose: the exact offset when the parts lie clear of it (tabletop's own clear_of test), else the
    same direction scaled down in steps until clear (0 = nominal); the realised pose is logged;
  * clutter: exactly k extra parts drawn (the engine still drops any it cannot place), touching on/off;
  * camera jitter and light ranges for the episode's visual draw.
Every _draw_episode is logged (task, seed, fixture, clutter count, instruction, part start poses and xy,
camera offsets, light) so the analysis uses realised values. Nothing else in the engine changes.
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys

sys.path[:0] = ["/engine", os.getcwd()]
argv = sys.argv[1:]
OVR_PATH, LOG_PATH = argv[0], argv[1]
ENGINE_ARGS = argv[argv.index("--") + 1:] if "--" in argv else []
OVR = {int(k): v for k, v in json.load(open(OVR_PATH)).items()}

import numpy as np  # noqa: E402

from rc_engine.tasks import tabletop, variation  # noqa: E402
from rc_engine.tasks.fixture import FIXTURE_ORIGIN, NOMINAL_YAW, FixturePose  # noqa: E402

_orig_stream = variation.stream
_orig_draw_fixture = variation.draw_fixture
_orig_draw_visuals = variation.draw_visuals
_orig_draw_clutter = tabletop.TabletopEnv._draw_clutter
_orig_draw_episode = tabletop.TabletopEnv._draw_episode
_FORCE: dict[int, int] = {}
_REAL: dict[int, dict] = {}


class _Forced:
    """The clutter stream with its first integers() (the clutter count) forced."""

    def __init__(self, g, k):
        self._g, self._k, self._used = g, k, False

    def integers(self, *a, **kw):
        if not self._used:
            self._used = True
            hi = a[1] if len(a) > 1 else a[0]
            return np.int64(min(self._k, int(hi) - 1))
        return self._g.integers(*a, **kw)

    def __getattr__(self, name):
        return getattr(self._g, name)


def stream(seed, name):
    g = _orig_stream(seed, name)
    if name == "clutter" and int(seed) in _FORCE:
        return _Forced(g, _FORCE[int(seed)])
    return g


def draw_fixture(ep, profile, shapes, clear_of, tries=60):
    o = OVR.get(int(ep.seed))
    if not o or "fixture" not in o:
        return _orig_draw_fixture(ep, profile, shapes, clear_of, tries)
    dx, dy, dyaw = o["fixture"]
    for s in (1.0, 0.85, 0.7, 0.55, 0.4, 0.25, 0.1, 0.0):
        pose = FixturePose(FIXTURE_ORIGIN[0] + dx * s, FIXTURE_ORIGIN[1] + dy * s, NOMINAL_YAW + math.radians(dyaw * s))
        if clear_of(pose, shapes):
            ep.fixture = pose
            _REAL.setdefault(int(ep.seed), {})["fixture_scale"] = s
            return
    _REAL.setdefault(int(ep.seed), {})["fixture_scale"] = -1


def draw_visuals(ep, profile, cameras):
    o = OVR.get(int(ep.seed))
    if o:
        kw = {}
        if "camera" in o:
            kw.update(camera_pos_m=float(o["camera"][0]), camera_rot_deg=float(o["camera"][1]))
        light = o.get("light")
        if light:
            kw.update(light_azimuth_deg=float(light["azimuth_deg"]), light_elevation_deg=tuple(light["elevation_deg"]),
                      light_intensity=tuple(light["intensity"]), light_kelvin=tuple(light["kelvin"]),
                      ambient=tuple(light["ambient"]))
        profile = dataclasses.replace(profile, **kw)
    return _orig_draw_visuals(ep, profile, cameras)


def _draw_clutter(self, ep, profile, layout, shapes):
    o = OVR.get(int(ep.seed))
    if o and "clutter" in o:
        k = int(o["clutter"])
        profile = dataclasses.replace(profile, clutter_max=k, clutter_touching=bool(o.get("touching", False)))
        _FORCE[int(ep.seed)] = k
        try:
            return _orig_draw_clutter(self, ep, profile, layout, shapes)
        finally:
            _FORCE.pop(int(ep.seed), None)
    return _orig_draw_clutter(self, ep, profile, layout, shapes)


def _draw_episode(self, seed, profile_name, room=None):
    ep, layout = _orig_draw_episode(self, seed, profile_name, room)
    try:
        f = ep.fixture
        rec = {"task": self.task.task_id, "seed": int(seed), "profile": profile_name,
               "fixture": [round(f.x - FIXTURE_ORIGIN[0], 4), round(f.y - FIXTURE_ORIGIN[1], 4),
                           round(math.degrees(f.yaw - NOMINAL_YAW), 2)],
               "clutter_n": len(ep.clutter_pose), "instruction": ep.instruction, "room": ep.room,
               "parts": {n: {"pose": s.pose, "xy": [round(float(s.xy[0]), 3), round(float(s.xy[1]), 3)]}
                         for n, s in layout.items()},
               "camera": {c: [round(float(np.linalg.norm(d)), 4), round(float(np.degrees(np.linalg.norm(r))), 2)]
                          for c, (d, r) in ep.camera_offset.items()},
               "light_dir": [round(float(v), 3) for v in ep.light_dir],
               "light_scale": [round(float(v), 3) for v in ep.light_scale], "ambient": round(float(ep.ambient_scale), 3),
               **_REAL.get(int(seed), {})}
        with open(LOG_PATH, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    except Exception as exc:  # logging must never break an episode
        print("[domain_sweep] log failed:", exc, flush=True)
    return ep, layout


variation.stream = stream
variation.draw_fixture = draw_fixture
variation.draw_visuals = draw_visuals
tabletop.TabletopEnv._draw_clutter = _draw_clutter
tabletop.TabletopEnv._draw_episode = _draw_episode

if __name__ == "__main__":
    from rc_engine.__main__ import main
    main(ENGINE_ARGS)
