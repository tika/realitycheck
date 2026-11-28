"""Extract unverified bore-visibility candidates from the pinned real demos."""

import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

import cv2
import numpy as np


EPISODES = (0, 3, 5, 6, 7, 8)
REVISION = "39a058fa0a71ab0ae60dbdc14a83bab9e4964551"
CAMERA_ANCHORS = {
    "wrist": ((289, 54, 8), (291, 105, 5), (293, 151, 9)),
    "left": ((330, 185, 5), (275, 192, 4), (232, 199, 6)),
    "right": ((297, 146, 7), (314, 169, 4), (332, 195, 8)),
}
STATES = ("open", "occluded", "seated", "unknown")


def load_pipeline(directory):
    path = directory / "pipeline.py"
    spec = importlib.util.spec_from_file_location("hole_state_augment_pipeline", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if module.REVISION != REVISION:
        raise ValueError("Wrong pinned augmentation dataset revision")
    return module


def sample_indices(length, count):
    if length < 1 or count < 1:
        raise ValueError("Frame count and episode length must be positive")
    return np.linspace(0, length - 1, min(length, count)).round().astype(int).tolist()


def disk(shape, x, y, radius):
    yy, xx = np.ogrid[:shape[0], :shape[1]]
    return (xx - x) ** 2 + (yy - y) ** 2 <= radius ** 2


def prelabel(hsv, fixture, x, y, radius, allow_open):
    core = disk(fixture.shape, x, y, radius * 0.65)
    surround = disk(fixture.shape, x, y, radius * 2.3)
    rim = surround & ~disk(fixture.shape, x, y, radius * 1.25)
    if not core.any() or not rim.any():
        return "unknown", "border"
    non_blue_dark = ((hsv[..., 0] < 75) | (hsv[..., 0] > 120) | (hsv[..., 1] < 45)) & (hsv[..., 2] < 155)
    context = disk(fixture.shape, x, y, max(23, radius * 3.5))
    if non_blue_dark[core].mean() >= 0.55 and non_blue_dark[rim].mean() >= 0.32 and fixture[context].mean() >= 0.12:
        return "occluded", "dark_non_blue_crosses_rim"
    blue = (hsv[..., 0] >= 75) & (hsv[..., 0] <= 120) & (hsv[..., 1] >= 60)
    values = hsv[..., 2].astype(float)
    if (allow_open and fixture[rim].mean() >= 0.65 and blue[core].mean() >= 0.70
            and np.median(values[rim]) - np.median(values[core]) >= 24):
        return "open", "blue_rim_and_dark_blue_interior"
    return "unknown", "insufficient_visual_evidence"


class Locator:
    def __init__(self, rgb, fixture, camera):
        self.camera = camera
        self.anchors = np.asarray(CAMERA_ANCHORS[camera], dtype=np.float32)
        self.sift = cv2.SIFT_create(contrastThreshold=0.012)
        self.matcher = cv2.BFMatcher()
        self.points, self.descriptors = self.features(rgb, fixture)

    def features(self, rgb, fixture):
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        mask = cv2.dilate(fixture.astype(np.uint8), np.ones((9, 9), dtype=np.uint8))
        return self.sift.detectAndCompute(gray, mask)

    def locate(self, rgb, fixture):
        points, descriptors = self.features(rgb, fixture)
        if self.descriptors is not None and descriptors is not None and len(descriptors) >= 2:
            matches = [a for a, b in self.matcher.knnMatch(self.descriptors, descriptors, k=2)
                       if a.distance < 0.73 * b.distance]
            if len(matches) >= 6:
                src = np.float32([self.points[m.queryIdx].pt for m in matches])
                dst = np.float32([points[m.trainIdx].pt for m in matches])
                transform, keep = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=2.5)
                if transform is not None and keep.sum() >= 6:
                    inliers = src[keep.ravel().astype(bool)]
                    scale = np.linalg.norm(transform[0, :2])
                    centers = cv2.transform(self.anchors[None, :, :2], transform)[0]
                    if (np.ptp(inliers, axis=0).min() >= 17 and 0.6 <= scale <= 1.7
                            and all(self.near_fixture(fixture, x, y, 22 * scale) for x, y in centers)):
                        return np.column_stack((centers, self.anchors[:, 2] * scale)), "fixture_registration"
        if self.camera != "wrist":
            plausible = [self.near_fixture(fixture, x, y, 23) for x, y, _ in self.anchors]
            if sum(plausible) >= 2:
                return self.anchors, "fixed_side_projection"
        return None, "not_localized"

    @staticmethod
    def near_fixture(fixture, x, y, radius):
        h, w = fixture.shape
        return 0 <= x < w and 0 <= y < h and np.count_nonzero(disk((h, w), x, y, radius) & fixture) >= 30


def sample_episode(pipeline, root, metadata, camera, indices):
    path, start = pipeline.source_video(root, metadata, camera)
    wanted = set(indices)
    frames = {}
    for index, rgb in enumerate(pipeline.read_frames(path, start, metadata["length"])):
        if index in wanted:
            frames[index] = rgb
    return frames


def write_image(path, rgb):
    if not cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)):
        raise OSError(f"Could not write {path}")


def contact_sheet(out, rows):
    cells = []
    for state in STATES:
        candidates = [r for r in rows if r["label"] == state and r["crop"]]
        chosen = []
        for camera in ("wrist", "right", "left"):
            views = [r for r in candidates if r["camera"] == camera]
            if views:
                chosen.extend(views[i] for i in sample_indices(len(views), 2))
        panel = np.full((130, 6 * 160, 3), 24, dtype=np.uint8)
        cv2.putText(panel, f"{state}: {len(candidates)} crops; unverified", (8, 19),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.56, (255, 255, 255), 1, cv2.LINE_AA)
        for col, row in enumerate(chosen[:6]):
            x0 = col * 160
            image = cv2.imread(str(out / row["crop"]))
            tile = cv2.resize(image, (78, 78), interpolation=cv2.INTER_NEAREST)
            panel[26:104, x0 + 40:x0 + 118] = cv2.cvtColor(tile, cv2.COLOR_BGR2RGB)
            tag = f"ep{row['episode']} {row['camera']} f{row['frame_index']} b{row['bore']}"
            cv2.putText(panel, tag, (x0 + 5, 121), cv2.FONT_HERSHEY_SIMPLEX,
                        0.42, (255, 255, 255), 1, cv2.LINE_AA)
        cells.append(panel)
    write_image(out / "examples.png", np.vstack(cells))


def extract(pipeline, source, out, episodes, count):
    held_out = pipeline.held_out_split(pipeline.TASK_EPISODES)
    if len(episodes) != len(set(episodes)) or not set(episodes) <= pipeline.TRAIN - held_out:
        raise ValueError("Only distinct train episode IDs may be sampled")
    if count < 1:
        raise ValueError("Frame count must be positive")
    _, anchor_meta = pipeline.recording(source, 0)
    locators = {}
    for cam in pipeline.CAMERAS:
        path, start = pipeline.source_video(source, anchor_meta, cam)
        rgb, = pipeline.read_frames(path, start, 1)
        locators[cam] = Locator(rgb, pipeline.fixture_mask(rgb), cam)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    crops = out / "crops"
    crops.mkdir()
    rows = []
    for episode in episodes:
        _, metadata = pipeline.recording(source, episode)
        indices = sample_indices(metadata["length"], count)
        for camera in pipeline.CAMERAS:
            for index, rgb in sample_episode(pipeline, source, metadata, camera, indices).items():
                fixture = pipeline.fixture_mask(rgb)
                hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
                centers, localization = locators[camera].locate(rgb, fixture)
                for bore in range(1, 4):
                    label, reason, box, crop = "unknown", "not_localized", None, None
                    if centers is not None:
                        x, y, radius = centers[bore - 1]
                        x, y = int(round(x)), int(round(y))
                        pad = max(14, int(np.ceil(radius * 2.5)))
                        h, w = fixture.shape
                        if pad <= x < w - pad and pad <= y < h - pad:
                            label, reason = prelabel(hsv, fixture, x, y, radius, camera != "left")
                            box = [x - pad, y - pad, x + pad, y + pad]
                            crop = f"crops/ep{episode}_{camera}_f{index}_b{bore}.png"
                            write_image(out / crop, rgb[box[1]:box[3], box[0]:box[2]])
                    rows.append(dict(
                        dataset_revision=REVISION, split="train", episode=episode, camera=camera,
                        frame_index=index, timestamp_ms=1000 * index // pipeline.FPS, bore=bore,
                        label=label, label_type="auto_prelabel", human_verified=False,
                        localization=localization, reason=reason, bbox_xyxy=box, crop=crop,
                    ))
    with (out / "manifest.jsonl").open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    contact_sheet(out, rows)
    for cam in pipeline.CAMERAS:
        counts = Counter(r["label"] for r in rows if r["camera"] == cam)
        print(f"{cam}: {dict((state, counts[state]) for state in STATES)}")
    print(f"{len(rows)} candidates; {sum(r['crop'] is not None for r in rows)} crops; {out / 'examples.png'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--augment-dir", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New private directory outside Git")
    parser.add_argument("--episodes", type=int, nargs="+", default=EPISODES)
    parser.add_argument("--frames", type=int, default=10)
    args = parser.parse_args()
    extract(load_pipeline(args.augment_dir), args.source, args.out, args.episodes, args.frames)


if __name__ == "__main__":
    main()
