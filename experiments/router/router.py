"""Router: one judged entry point over the team's two camera-only policies, one owner per episode.

    manifest entry_point: "policy.router:RouterPolicy"

load() loads both policies. On the first observation of an episode the instruction text is sorted into a
family (a conservative text rule that must agree with the shared policy's own parser, else "unknown"),
ROUTES says which policy owns that family, and every later act() of that episode goes to the same
policy. Routing reads the instruction only, never the task id. An exception in the owner's act() is
answered with a zero action (a crash would end the judged run).

Weights, one folder (RC_WEIGHTS_DIR), no second copy of the detector:
  rc_v1/part_seg.pt, rc_v1/fixture_pose.pt   the shared policy (natalie)
  rc_v1/part_seg.pt                          is also Tika's 14-class YOLO11s-seg (the same file as his best.pt,
                                             same sha256); his loader only looks for the name best.pt, so it is
                                             given a link of that name in a scratch folder (TIKA_WEIGHT_FILES)
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

try:  # the judged image and the starter both provide rc_sdk
    from rc_sdk.policy import Policy
except ImportError:  # pragma: no cover
    Policy = object

from .rc_v1.instructions import STAND_RE, parse_goals

# --------------------------------------------------------------------------------------------------
# Routing table (DATA). family -> "natalie" (the scripted shared policy) | "tika" (his vision-IK policy).
# Change one line here to move a family.
#
# This merge (28 Nov, scripted e058d1d + pair-skills patch, Tika 67360b0) was built before it was tested:
# only ring goes to Tika, the one family where his own current-pack check (4/5, mean 62) beats the
# scripted policy (25). Everything else, and anything not recognised, stays scripted, so the tray task
# the judges already score is not put at risk.
# --------------------------------------------------------------------------------------------------
ROUTES: dict[str, str] = {
    "tray": "natalie",                # a part into the tray
    "fixture_pair_small": "natalie",  # the public task: the smaller (or nearer) bolt and the nut
    "stand": "natalie",               # a bolt standing on its head in the tray
    "ring": "tika",                   # a washer onto or around a standing bolt (see TIKA_NEEDS)
    "stack": "natalie",               # a washer over a bore, then a bolt through it
    "pair_other": "natalie",          # a bolt and a nut named by size
    "unknown": "natalie",
}
# Families where Tika's own instruction parser must recognise the wording, else the episode goes to natalie:
# family -> the key of modal_rc.goal_graph._parse_instruction_hints that has to be true. Without that hint he
# never plans the washer-onto-bolt goal (measured at 4216647: 0.0 over 16 starts on a wording he did not
# know, 17.4 on one he did). At 67360b0 his list has "standing bolt" but still misses a size in between
# ("around the standing M24 bolt"): that wording goes to natalie until his parser covers it.
TIKA_NEEDS: dict[str, str] = {"ring": "mentions_onto_bolt"}
# Where Tika's detector may be, relative to RC_WEIGHTS_DIR: the first that exists is used.
TIKA_WEIGHT_FILES = ("tika_v3/best.pt", "best.pt", "rc_v1/part_seg.pt")
TIKA_SAFETY_FILTER = True             # pass Tika's actions through the shared policy's safety checks (tika_safety.py)
MAX_EPISODES = 8
SEAT_WORDS = {"hole", "bore", "pocket"}


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text))


def classify(instruction: str) -> str:
    """Instruction text -> family. Anything the rules are not sure about is "unknown"."""
    text = " ".join(str(instruction or "").lower().split())
    try:
        goals = parse_goals(text)
    except Exception:
        return "unknown"
    words = _words(text)
    parts = {w.rstrip("s") for w in words} & {"bolt", "nut", "washer"}
    standing = bool(STAND_RE.search(text))
    seats = words & SEAT_WORDS
    if len(goals) == 1:
        g = goals[0]
        if g["shape"] == "washer" and g["on"] == "bolt" and g["seat"] is None and parts == {"washer", "bolt"} and not seats:
            return "ring"
        if g["shape"] == "bolt" and g["seat"] == "tray" and g["pose"] == "standing" and parts == {"bolt"} and not seats:
            return "stand"
        if g["seat"] == "tray" and g["pose"] is None and g["on"] is None and len(parts) == 1 and not seats and not standing:
            return "tray"
        return "unknown"
    if len(goals) == 2:
        by_shape = {g["shape"]: g for g in goals}
        washer, bolt, nut = by_shape.get("washer"), by_shape.get("bolt"), by_shape.get("nut")
        if (washer and bolt and parts == {"washer", "bolt"} and washer["seat"] == "hole" and washer["on"] is None
                and bolt["seat"] == "hole" and bolt["on"] == "washer" and "through" in words):
            return "stack"
        if (bolt and nut and parts == {"bolt", "nut"} and bolt["seat"] == "hole" and bolt["on"] is None
                and nut["seat"] == "pocket" and nut["on"] is None and not standing and "tray" not in seats):
            relative = bolt["size"] == "small" or bolt["near"] is not None
            if relative and bolt["size_mm"] is None:
                return "fixture_pair_small"
            if bolt["size_mm"] is not None or nut["size_mm"] is not None:
                return "pair_other"
    return "unknown"


class RoutedEpisode:
    """What the router remembers about one episode. `phase` and `notes` are what run tools read."""

    def __init__(self, family: str, owner: str, note: str) -> None:
        self.family = family
        self.owner = owner
        self.note = note
        self.gripper = 1.0
        self.errors = 0
        self.filtered = 0
        self.inner: Any = None       # the owner's own per-episode state, when it keeps one
        self.policy: Any = None

    @property
    def phase(self) -> str:
        if self.inner is not None:
            return str(getattr(self.inner, "phase", ""))
        return f"{self.owner}:{getattr(self.policy, 'state', '')}"

    @property
    def notes(self) -> str:
        extra = f" errors={self.errors}" if self.errors else ""
        extra += f" filtered={self.filtered}" if self.filtered else ""
        return f"{self.note}{extra} | {getattr(self.inner, 'notes', '')}"


class RouterPolicy(Policy):
    routes = ROUTES
    safety_filter = TIKA_SAFETY_FILTER

    def __init__(self) -> None:
        self.subs: dict[str, Any] = {}
        self.load_errors: dict[str, str] = {}
        self.load_note = ""
        self.episodes: dict[str, RoutedEpisode] = {}
        self.safety = None

    # ------------------------------------------------------------------ loading
    @staticmethod
    def _load_natalie() -> Any:
        from .rc_v1.policy import NataliePolicyV1
        policy = NataliePolicyV1()
        policy.load()
        return policy

    @staticmethod
    def _load_tika() -> Any:
        from .tika_v3 import VisionIKPolicyV3
        root = Path(os.environ.get("RC_WEIGHTS_DIR") or "/weights")
        before = os.environ.get("RC_WEIGHTS_DIR")
        folder = _tika_weights_folder(root)
        if folder is not None:                                   # his load() reads RC_WEIGHTS_DIR/best.pt
            os.environ["RC_WEIGHTS_DIR"] = str(folder)
        try:
            policy = VisionIKPolicyV3()
            policy.load()
        finally:
            if before is None:
                os.environ.pop("RC_WEIGHTS_DIR", None)
            else:
                os.environ["RC_WEIGHTS_DIR"] = before
        return policy

    def load(self) -> None:
        started = time.time()
        # Judged runs are offline and only /scratch is writable (the shared policy's load() sets the same two):
        # set them here too, so they hold for Tika's detector even if the shared policy fails to load.
        scratch = Path("/scratch") if Path("/scratch").is_dir() else Path(os.environ.get("TMPDIR", "/tmp"))
        os.environ.setdefault("YOLO_CONFIG_DIR", str(scratch / "ultralytics"))
        os.environ.setdefault("YOLO_OFFLINE", "1")
        seconds = {}
        for name, loader in (("natalie", self._load_natalie), ("tika", self._load_tika)):
            tick = time.time()
            try:
                self.subs[name] = loader()
            except Exception as failure:      # one policy failing to load must not take the other down
                self.load_errors[name] = repr(failure)[:200]
                print(f"[router] {name} failed to load:", flush=True)
                traceback.print_exception(type(failure), failure, failure.__traceback__)
            seconds[name] = time.time() - tick
        if not self.subs:
            raise RuntimeError(f"no policy loaded: {self.load_errors}")
        if self.safety_filter and "tika" in self.subs:
            try:
                from .tika_safety import SafetyFilter
                self.safety = SafetyFilter()
            except Exception as failure:
                self.load_errors["tika_safety"] = repr(failure)[:200]
                print(f"[router] safety filter unavailable: {failure!r}", flush=True)
        self.load_note = (f"load {time.time() - started:.1f}s (natalie {seconds['natalie']:.1f}, tika {seconds['tika']:.1f}) "
                          f"peak_rss {_peak_rss_gib():.2f}GiB" + (f" load_errors={self.load_errors}" if self.load_errors else ""))
        print(f"[router] ready: {sorted(self.subs)} | {self.load_note}", flush=True)

    # ------------------------------------------------------------------ routing
    def _open(self, ep_id: str, obs: dict[str, Any]) -> RoutedEpisode:
        family = classify(obs.get("instruction", ""))
        wanted = self.routes.get(family, self.routes["unknown"])
        why = ""
        if wanted == "tika" and family in TIKA_NEEDS and "tika" in self.subs and not self._tika_hint(obs, TIKA_NEEDS[family]):
            wanted, why = "natalie", f" (tika lacks hint {TIKA_NEEDS[family]})"
        owner = wanted if wanted in self.subs else next(iter(self.subs))
        note = f"router: family={family} owner={owner}{why}" + ("" if owner == wanted else f" (wanted {wanted}: not loaded)")
        episode = RoutedEpisode(family, owner, f"{note} | {self.load_note}")
        episode.policy = self.subs[owner]
        self.episodes[ep_id] = episode
        if len(self.episodes) > MAX_EPISODES:
            self.episodes.pop(next(iter(self.episodes)))
        print(f"[router] episode {ep_id}: {note}", flush=True)
        return episode

    @staticmethod
    def _tika_hint(obs: dict[str, Any], key: str) -> bool:
        """Does Tika's own instruction parser set this hint for the episode's text? False if it cannot say."""
        try:
            from modal_rc.goal_graph import _parse_instruction_hints
            return bool(_parse_instruction_hints(str(obs.get("instruction", ""))).get(key))
        except Exception:
            return False

    def act(self, obs: dict[str, Any]) -> dict[str, Any]:
        ep_id = str(obs.get("episode_id"))
        episode = self.episodes.get(ep_id) or self._open(ep_id, obs)
        try:
            action = episode.policy.act(obs)
            if episode.owner == "tika" and self.safety is not None:
                action, changed, command = self.safety.apply(ep_id, obs, action, episode.policy.q_target)
                if changed:   # his planner steps from the command it believes it sent: tell it what was really sent
                    episode.filtered += changed
                    episode.policy.q_target = command.copy()
            episode.gripper = _last_gripper(action, episode.gripper)
        except Exception as failure:          # never crash a judged run: hold still and say why
            episode.errors += 1
            if episode.errors <= 3:
                print(f"[router] episode {ep_id} step {obs.get('step')}: {episode.owner} raised {failure!r}", flush=True)
            action = {"type": "joint_delta", "values": [0.0] * 6, "gripper": float(episode.gripper)}
        if episode.inner is None:
            episode.inner = getattr(episode.policy, "episodes", {}).get(ep_id)
        return action


class TikaFilteredPolicy(RouterPolicy):
    """Measurement only, not a judged entry point: every episode to Tika's policy, through the safety filter."""
    routes = {family: "tika" for family in ROUTES}
    safety_filter = True


class NatalieOnlyPolicy(RouterPolicy):
    """Measurement only: every episode to the shared policy."""
    routes = {family: "natalie" for family in ROUTES}


class TikaUnfilteredPolicy(TikaFilteredPolicy):
    """Measurement only: every episode to Tika's policy as it is, on the stand-in robot model."""
    safety_filter = False


def _tika_weights_folder(root: Path) -> Path | None:
    """A folder that holds Tika's detector under the name his loader looks for (best.pt), or None."""
    for relative in TIKA_WEIGHT_FILES:
        found = root / relative
        if not found.is_file():
            continue
        if found.name == "best.pt":
            return found.parent
        # Judged runs can only write under /scratch (the shared policy's load() makes the same choice);
        # the other places are tried in case that one cannot be written.
        for scratch in ("/scratch", os.environ.get("TMPDIR") or "", tempfile.gettempdir(), "/dev/shm"):
            if not scratch or not Path(scratch).is_dir():
                continue
            folder = Path(scratch) / "tika_v3_weights"
            link = folder / "best.pt"
            try:
                folder.mkdir(parents=True, exist_ok=True)
                if link.is_symlink() or link.exists():
                    link.unlink()
                try:
                    link.symlink_to(found)
                except OSError:
                    shutil.copyfile(found, link)
            except OSError:
                continue
            if link.is_file():
                return folder
    return None


def _last_gripper(action: dict[str, Any], default: float) -> float:
    last = action["actions"][-1] if action.get("type") == "action_chunk" else action
    return float(last.get("gripper", default))


def _peak_rss_gib() -> float:
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / (1024 ** 3 if sys.platform == "darwin" else 1024 ** 2)
    except Exception:
        return float("nan")
