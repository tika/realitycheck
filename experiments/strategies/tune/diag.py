import json
from collections import Counter
from pathlib import Path
rows = [r for r in json.loads((Path(__file__).resolve().parent / "results.json").read_text()) if r["variant"] == "nominal"]
miss = [r for r in rows if not r["detected"]]
print(Counter((r["truth"], r["part_id"][5:8], r["n_detections_of_part"]) for r in miss))
print(Counter(r["task"] for r in miss), Counter(r["task"] for r in rows))
