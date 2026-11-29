"""Write each of Tika's 24 suite tasks into its own engine pack folder: tasks/<task_id>/<task_id>.json."""
import json, sys
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(src / "experiments/posefit/eval_suite"))
from suite_tasks import all_suite_tasks
labels = {}
for label, group, spec in all_suite_tasks():
    if isinstance(spec, dict):
        doc = dict(spec)
    elif str(spec).endswith(".json"):
        doc = json.loads((src / "experiments/posefit" / str(spec).split("experiments/posefit/", 1)[-1]).read_text())
    else:
        labels[label] = {"group": group, "task": str(spec), "builtin": True}
        continue
    doc.setdefault("visibility", "hidden")   # his runner: default_visibility="hidden"
    tid = doc["task_id"]
    (out / tid).mkdir(parents=True, exist_ok=True)
    (out / tid / f"{tid}.json").write_text(json.dumps(doc, indent=1))
    labels[label] = {"group": group, "task": tid, "builtin": False}
(out.parent / "labels.json").write_text(json.dumps(labels, indent=1))
print(len(labels), "tasks")
