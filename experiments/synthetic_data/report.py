"""Audit completed pilot artifacts and emit per-family and per-seed results."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, median

from PIL import Image

from matrix import FAMILIES


def report(root, expected, output):
    rows = []
    groups = defaultdict(list)
    images = total_bytes = 0
    for path in sorted(root.glob("[0-9]*/result.json")):
        row = json.loads(path.read_text())
        if path.parent.name != f"{row['index']:07d}":
            raise ValueError(f"index mismatch at {path}")
        files = sorted(path.parent.rglob("*.jpg"))
        expected_files = set()
        if row["mode"] == "frames":
            expected_files = {"left.jpg", "right.jpg"}
            expected_files.update(f"step-{s['step']:04d}/wrist.jpg" for s in row["wrist"])
        if {str(f.relative_to(path.parent)) for f in files} != expected_files:
            raise ValueError(f"frame/label mismatch: {path}")
        for file in files:
            with Image.open(file) as im:
                if im.size != (640, 360) or im.format != "JPEG":
                    raise ValueError(f"invalid frame {file}")
                im.load()
        size = sum(f.stat().st_size for f in files)
        if size != row["image_bytes"] or len(files) != row["images"]:
            raise ValueError(f"recorded sizes disagree for {path}")
        if (row["expert"] == "unavailable") != (row["success"] is None and row["score"] is None):
            raise ValueError(f"inconsistent scorer data: {path}")
        images += len(files)
        total_bytes += size + path.stat().st_size
        groups[row["family"]].append(row)
        rows.append(row)
    if expected != len(rows) or len({r["seed"] for r in rows}) != expected:
        raise ValueError(f"expected {expected} distinct episodes, found {len(rows)}")
    if len({(r["pack"], r["split"], r["generator"], r["mode"], r["safety"]) for r in rows}) != 1:
        raise ValueError("mixed pack, modes, generator versions, splits or safety settings")
    rows.sort(key=lambda r: r["index"])
    output.mkdir(exist_ok=True, parents=True)
    with (output / "seeds.csv").open("w", newline="") as f:
        fields = ["index", "seed", "family", "task", "expert", "success", "score", "steps",
                  "protective_stop", "images", "image_bytes", "seconds"]
        writer = csv.DictWriter(f, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow(dict(r, protective_stop=(r["protective_stop"] or {}).get("limit", "")))
    summary = {"pack": rows[0]["pack"], "split": rows[0]["split"], "safety": rows[0]["safety"],
               "generator_sha256": rows[0]["generator"], "episodes": expected,
               "seconds_per_episode_mean": mean(r["seconds"] for r in rows),
               "seconds_per_episode_median": median(r["seconds"] for r in rows),
               "frames": images, "bytes": total_bytes, "bytes_per_episode": total_bytes / expected,
               "families": {}}
    for family in FAMILIES:
        members = groups[family]
        attempted = [r for r in members if r["success"] is not None]
        summary["families"][family] = {
            "starts": len(members), "attempts": len(attempted), "successes": sum(r["success"] for r in attempted),
            "mean_score": mean(r["score"] for r in attempted) if attempted else None,
            "protective_stops": dict(Counter(r["protective_stop"]["limit"] for r in attempted if r["protective_stop"])),
        }
    summary["target_start_classes"] = dict(Counter(part["state"] for r in rows for part in r["parts"]
            if part["name"] in ("target", "small_bolt", "nut", "washer")))
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--expected", required=True, type=int)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    report(args.root, args.expected, args.out)
