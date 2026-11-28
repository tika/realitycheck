"""Render a small, private review subset from explicit real-footage selections."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from extract import CAMERA_ANCHORS, REVISION, load_pipeline, prelabel, sample_episode, write_image


def selections(recipe, train):
    seen = set()
    names = set()
    for group in recipe:
        episode, camera, bore = (group[k] for k in ("episode", "camera", "bore"))
        other = group.get("evidence_camera")
        if (episode not in train or camera not in CAMERA_ANCHORS or bore not in (1, 2, 3)
                or (other is not None and (other not in CAMERA_ANCHORS or other == camera))):
            raise ValueError("Invalid train episode, camera, or bore")
        frames = [item["frame"] for item in group["items"]]
        if len(frames) != 3 or frames != sorted(set(frames)) or frames[0] < 0:
            raise ValueError("Expected sorted, distinct episode-local frame indices")
        if [item["phase"] for item in group["items"]] != ["before", "during", "after"]:
            raise ValueError("Expected one before/during/after triplet per group")
        if group["name"] in names or (other and not group.get("correspondence")):
            raise ValueError("Expected unique group names and explicit cross-view correspondence")
        names.add(group["name"])
        for item in group["items"]:
            key = (episode, camera, item["frame"], bore)
            if key in seen:
                raise ValueError(f"Duplicate primary crop: {key}")
            seen.add(key)
    return recipe


def evidence_record(pipeline, source, image, shard, start, camera, frame, bore, filename):
    x, y, radius = CAMERA_ANCHORS[camera][bore - 1]
    pad = 32
    bbox = [x - pad, y - pad, x + pad, y + pad]
    hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
    label, reason = prelabel(hsv, pipeline.fixture_mask(image), x, y, radius, camera != "left")
    return {
        "camera": camera, "frame_index": frame, "timestamp_ms": 1000 * frame // pipeline.FPS,
        "bore": bore, "bbox_xyxy": bbox, "crop": filename,
        "source_shard": str(shard.relative_to(source)), "source_shard_sha256": pipeline.checksum(shard),
        "source_shard_frame_index": start + frame, "auto_prelabel": label, "prelabel_reason": reason,
    }


def visual_decision(item, evidence):
    visible = item.get("visual", "unknown")
    corroboration = item.get("evidence_visual", "unknown")
    if visible not in ("open", "occluded", "unknown") or corroboration not in ("open", "unknown"):
        raise ValueError("Invalid visual decision")
    if corroboration == "open" and not evidence:
        raise ValueError("Open corroboration requires a synchronized evidence crop")
    return {
        "reviewer": "assistant_visual_inspection",
        "view_state": visible, "evidence_view_state": corroboration,
        "physical_occupancy": "empty" if visible == "open" or corroboration == "open" else "unknown",
        "note": item.get("note", ""),
    }


def render_sheet(rows, out):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    width, height = 300, 132
    sheet = np.full((35 + (height + 24) * len(groups), width * 3, 3), 27, dtype=np.uint8)

    def caption(text, x, y, scale=0.45):
        cv2.putText(sheet, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (240, 240, 240), 1, cv2.LINE_AA)

    caption("Train footage | primary / synchronized context | auto: heuristic; visual: assistant inspected", 7, 21)
    for i, (group, batch) in enumerate(groups.items()):
        y = 35 + i * (height + 24)
        caption(group, 7, y + 15, 0.52)
        for j, row in enumerate(batch):
            x = width * j
            primary = row["primary"]
            decision = row["visual_review"]
            caption(f"#{row['id']:02} {row['phase']}  ep{row['episode']} f{primary['frame_index']} b{primary['bore']}", x + 7, y + 35)
            for k, record in enumerate((primary, row["synchronized_evidence"])):
                if record is None:
                    continue
                tile = cv2.imread(str(out / record["crop"]))
                tile = cv2.cvtColor(tile, cv2.COLOR_BGR2RGB)
                tile = cv2.resize(tile, (78, 78), interpolation=cv2.INTER_NEAREST)
                xx = x + 8 + 85 * k
                sheet[y + 42:y + 120, xx:xx + 78] = tile
                caption(record["camera"], xx, y + 135)
            caption(f"auto: {primary['auto_prelabel']}", x + 180, y + 64, 0.4)
            caption(f"visual: {decision['view_state']}", x + 180, y + 86, 0.4)
            caption(f"bore: {decision['physical_occupancy']}", x + 180, y + 108, 0.4)
    write_image(out / "review_sheet.png", sheet)


def build(pipeline, source, out, recipe):
    source = source.resolve()
    groups = selections(recipe, pipeline.TRAIN - pipeline.held_out_split(pipeline.TASK_EPISODES))
    wanted = defaultdict(set)
    for group in groups:
        for camera in (group["camera"], group.get("evidence_camera")):
            if camera:
                wanted[group["episode"], camera].update(item["frame"] for item in group["items"])
    sampled, provenance = {}, {}
    for (ep, camera), indices in wanted.items():
        _, metadata = pipeline.recording(source, ep)
        if max(indices) >= metadata["length"]:
            raise ValueError(f"Episode-local frame out of range for episode {ep}")
        sampled[ep, camera] = sample_episode(pipeline, source, metadata, camera, indices)
        provenance[ep, camera] = pipeline.source_video(source, metadata, camera)

    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / "crops").mkdir()
    rows = []
    for group in groups:
        ep, bore = group["episode"], group["bore"]
        for item in group["items"]:
            frame, number = item["frame"], len(rows) + 1

            def crop(camera, suffix):
                rgb = sampled[ep, camera][frame]
                shard, start = provenance[ep, camera]
                record = evidence_record(
                    pipeline, source, rgb, shard, start, camera, frame, bore, f"crops/{number:02}-{suffix}.png",
                )
                x0, y0, x1, y1 = record["bbox_xyxy"]
                write_image(out / record["crop"], rgb[y0:y1, x0:x1])
                return record

            primary = crop(group["camera"], "primary")
            other = group.get("evidence_camera")
            evidence = crop(other, "context") if other else None
            rows.append({
                "id": number, "episode": ep, "split": "train", "dataset_revision": REVISION,
                "group": group["name"], "category": group["category"], "phase": item["phase"],
                "label_type": "auto_prelabel", "human_verified": False,
                "primary": primary, "synchronized_evidence": evidence,
                "correspondence": group.get("correspondence") if evidence else None,
                "visual_review": visual_decision(item, evidence),
            })
    (out / "review_manifest.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    render_sheet(rows, out)
    print(f"{len(rows)} primary crops, {sum(bool(r['synchronized_evidence']) for r in rows)} synchronized crops")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("augment-dir", "source", "out", "recipe"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    build(load_pipeline(args.augment_dir), args.source, args.out, json.loads(args.recipe.read_text()))


if __name__ == "__main__":
    main()
