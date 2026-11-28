"""Export a pickled MT3 library to JSON for the weights repo (no pickle at judging time)."""
import json, pickle, sys, numpy as np
sys.path.insert(0, '.')
import mt3
demos = pickle.load(open(sys.argv[1], 'rb'))
def r(x): return np.round(np.asarray(x, float), 5).tolist()
out = [{"task": d.task, "family": d.family, "seed": d.seed, "score": round(d.score, 2),
        "cycles": [{"part": c.part, "drawing": c.drawing, "pose": c.pose, "target": c.target, "rel": r(c.rel),
                    "app_frame": getattr(c, "app_frame", "part:" + c.part),
                    "approach": [[r(p), r(R), float(g)] for p, R, g in c.approach],
                    "interact": [[r(p), r(R), float(g)] for p, R, g in c.interact]} for c in d.cycles]}
       for d in demos]
json.dump(out, open(sys.argv[2], 'w'), separators=(',', ':'))
print(len(out), 'demos ->', sys.argv[2])
