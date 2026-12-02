"""The policy patch: applies to clean 956857e, and network + classical parts merge as documented.

    uv run --quiet --no-project --python 3.12 --with numpy --with opencv-python-headless --with pillow \\
        --with pytest pytest -q test_integration_956857e.py

Skipped when the repo does not have commit 956857e (the patch is against that tree).
"""
from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DIFF = HERE / "perception_fallback_956857e_v3.diff"
COMMIT = "956857e"
BOLTS = ("bolt_m16x50", "bolt_m24x70", "bolt_m30x100")


@pytest.fixture(scope="module")
def perception(tmp_path_factory):
    root = tmp_path_factory.mktemp("policy")
    tar = subprocess.run(["git", "-C", str(REPO), "archive", COMMIT, "policy"], capture_output=True)
    if tar.returncode != 0:
        pytest.skip(f"commit {COMMIT} not in this repo")
    subprocess.run(["tar", "-x", "-C", str(root)], input=tar.stdout, check=True)
    subprocess.run(["patch", "-p1", "-s", "-d", str(root)], input=DIFF.read_bytes(), check=True)
    assert (root / "policy" / "rc_v1" / "fallback_detect.py").read_bytes() == (HERE / "fallback_detect.py").read_bytes()
    for name in [m for m in sys.modules if m == "policy" or m.startswith("policy.")]:
        del sys.modules[name]
    sys.path.insert(0, str(root))
    try:
        yield importlib.import_module("policy.rc_v1.perception")
    finally:
        sys.path.remove(str(root))


def est(part_id, xy, conf=0.9, detector="network", truncated=False):
    return SimpleNamespace(part_id=part_id, xy=np.asarray(xy, float), conf=conf, detector=detector, truncated=truncated)


def merge(perception, ests, classical, pids=BOLTS, **kw):
    return perception.Perception.classical_merge(None, ests, classical, pids, **kw)


def test_no_network_part_takes_the_classical_ones(perception):
    cls = [est("bolt_m16x50", (0.6, -0.3), detector="classical"), est("nut_m30", (0.7, -0.2), detector="classical")]
    out, notes = merge(perception, [], cls, resize=False, add=True)
    assert [e.part_id for e in out] == ["bolt_m16x50"]
    assert notes == ["classical detector supplied bolt_m16x50"]


def test_size_rule_gets_the_second_bolt_but_not_a_duplicate(perception):
    net = [est("bolt_m16x50", (0.60, -0.30))]
    cls = [est("bolt_m16x50", (0.61, -0.30), detector="classical"), est("bolt_m24x70", (0.55, -0.45), detector="classical")]
    out, notes = merge(perception, net, cls, resize=True, add=True, whole_only=True)
    assert [(e.part_id, e.detector) for e in out] == [("bolt_m16x50", "network"), ("bolt_m24x70", "classical")]
    assert notes == ["classical detector supplied bolt_m24x70"]


def test_size_rule_never_adds_a_part_cut_by_the_border(perception):
    net = [est("bolt_m24x70", (0.60, -0.30))]
    cls = [est("bolt_m16x50", (0.55, -0.45), detector="classical", truncated=True)]
    out, notes = merge(perception, net, cls, resize=True, add=True, whole_only=True)
    assert [e.part_id for e in out] == ["bolt_m24x70"] and notes == []


def test_confident_classical_size_replaces_the_network_label(perception):
    net = [est("bolt_m30x100", (0.60, -0.30))]
    cls = [est("bolt_m24x70", (0.61, -0.31), conf=0.85, detector="classical")]
    out, notes = merge(perception, net, cls, resize=True, add=False)
    assert [(e.part_id, e.detector) for e in out] == [("bolt_m24x70", "classical")]
    assert notes == ["classical detector resized bolt_m30x100 to bolt_m24x70"]
    out, notes = merge(perception, net, cls, pids=("bolt_m30x100",), resize=True, add=False)
    assert out == [] and notes == ["classical detector rejected bolt_m30x100 (it measures bolt_m24x70)"]


@pytest.mark.parametrize("rival", [dict(conf=0.5), dict(truncated=True), dict(xy=(0.70, -0.30))])
def test_network_label_stays_without_a_sure_contradiction(perception, rival):
    net = [est("bolt_m30x100", (0.60, -0.30))]
    kw = {"xy": (0.61, -0.31), "conf": 0.85, "detector": "classical", **rival}
    out, notes = merge(perception, net, [est("bolt_m24x70", **kw)], resize=True, add=False)
    assert [(e.part_id, e.detector) for e in out] == [("bolt_m30x100", "network")] and notes == []


def test_flags_off_means_untouched(perception):
    net = [est("bolt_m30x100", (0.60, -0.30))]
    cls = [est("bolt_m24x70", (0.61, -0.31), detector="classical"), est("bolt_m16x50", (0.5, -0.5), detector="classical")]
    out, notes = merge(perception, net, cls, resize=False, add=False)
    assert out == net and notes == []


# ------------------------------------------------------------------ v3: the fitted pose reaches the plans
def test_classical_estimates_carry_the_fitted_world_pose(perception):
    import json

    import cv2
    case = next(c for c in json.loads((HERE / "tests" / "data" / "cases.json").read_text()) if c["image"].startswith("bore_30-1"))
    geometry = importlib.import_module("policy.rc_v1.geometry")
    policy = importlib.import_module("policy.rc_v1.policy")
    cam = geometry.Camera(case["camera"]["pos"], case["camera"]["rot"], case["camera"]["fovy"])
    rgb = cv2.imread(str(HERE / "tests" / "data" / case["image"]))[..., ::-1]
    perc = object.__new__(perception.Perception)          # classical path only: no network, no weights
    ests = perc.classical_parts({"right": rgb}, {"right": cam}, tuple(case["fixture"]))
    assert policy.CLASSICAL_VETO is False and policy.CLASSICAL_FALLBACK and policy.CLASSICAL_POSE
    for b in case["bolts"]:
        head, tip = np.asarray(b["head"]), np.asarray(b["tip"])
        e = min((x for x in ests if x.part_id == b["part_id"]), key=lambda x: np.linalg.norm(x.head_xyz - head))
        truth = "standing" if b["elev_deg"] > 78 else "lying"
        assert e.detector == "classical" and e.pose == truth
        assert np.linalg.norm(e.head_xyz - head) < 0.008 and np.linalg.norm(e.tip_xyz - tip) < 0.008
        foot = head[:2] if truth == "standing" else None
        if foot is not None:                              # a standing bolt's xy is where it stands
            assert np.linalg.norm(e.xy - foot) < 0.006 and not e.head_known
        assert policy.bolt_posed(e, tuple(case["fixture"])) is e   # the plans get this pose, not a pixel re-fit
