"""For every missed bolt (nominal variant): is there a detection of ANY class within 40 px, at conf >= 0.25 or >= 0.05, and is the bolt inside the frame?"""
import json, math, os, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
SCRATCH = Path("/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad")
os.environ.setdefault("YOLO_OFFLINE", "1"); os.environ.setdefault("YOLO_CONFIG_DIR", str(SCRATCH / "ultralytics-cfg"))
sys.path.insert(0, str(SCRATCH / "policy-85c3dbc"))
import numpy as np
from PIL import Image
from policy.rc_v1.perception import Perception
W = SCRATCH / "weights-85c3dbc" / "rc_v1"
perc = Perception(str(W / "part_seg.pt"), None)
print("classes:", list(perc.parts.names.values()))
res = [r for r in json.loads((HERE / "results.json").read_text()) if r["variant"] == "nominal" and not r["detected"]]
truth = {}
for f in (HERE / "data").glob("truth-*.json"):
    for s in json.loads(f.read_text()):
        truth[(s["task"], s["seed"])] = s
def proj(cam, p):
    rel = np.asarray(cam["rot"]).T @ (np.asarray(p) - np.asarray(cam["pos"])); f = 0.5 * 360 / math.tan(math.radians(cam["fovy"]) / 2)
    return np.array([319.5 + f * rel[0] / -rel[2], 179.5 - f * rel[1] / -rel[2]])
out = Counter()
cache = {}
for r in res:
    s = truth[(r["task"], r["seed"])]; b = next(b for b in s["bolts"] if b["name"] == r["name"])
    mid = proj(s["right_cam"], 0.5 * (np.asarray(b["head"]) + np.asarray(b["tip"])))
    inside = 0 <= mid[0] < 640 and 0 <= mid[1] < 360
    key = (r["task"], r["seed"])
    if key not in cache:
        img = np.asarray(Image.open(HERE / "data" / f"{r['task']}-{r['seed']}-right.jpg").convert("RGB"))
        cache[key] = {c: perc.detect_parts(img, "right", conf=c) for c in (0.25, 0.02)}
    near = {c: sorted({i.part_id for i in cache[key][c] if np.linalg.norm(i.centroid - mid) < 40}) for c in (0.25, 0.02)}
    out[(r["truth"], r["part_id"][5:8], "inside" if inside else "OUTSIDE", "other-class@.25:" + ",".join(x[5:8] for x in near[0.25]) if near[0.25] else ("any@.02:" + ",".join(x[5:8] for x in near[0.02]) if near[0.02] else "nothing"))] += 1
for k, v in sorted(out.items()): print(v, k)
