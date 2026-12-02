"""A bolt's 3D pose from two pixels in one camera, using the part drawing. Numpy only.

One camera gives a ray per pixel, so the head and the tip each have one unknown (how far along the
ray). The drawing gives the head-to-tip length, which leaves one unknown. The last constraint is
physical: the bolt rests on the table. Every resting pose this task starts from is one member of a
one-parameter family, the tilt of the axis off vertical:

    tilt 0          standing on its head: head face on the table, tip straight above
    0 < tilt < 90   leaning: one edge of the head on the table, tip raised
    tilt about 90   lying on its side: the head's edge and the end of the shank on the table

For a tilt the heights of both points are known, so both rays can be cut at their heights, and the
tilt is right when the two cut points are the drawn length apart. `reconstruct` scores the two
fixed hypotheses (standing, lying) and solves the leaning one, then keeps the one that fits.

The keypoints are the engine's `bolt_points`: "head" is the centre of the head (half the head
height in from its outer face), "tip" is the end of the shank, both on the axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

STANDING, LEANING, LYING = "standing", "leaning", "lying"

LYING_FIT = 0.012            # metres: lying fits when the cut points are within this of the drawn length
STANDING_FIT = 0.010         # metres: standing fits when the tip is within this of straight above the head
LEAN_TILT_RANGE = (math.radians(8.0), math.radians(75.0))   # tilts searched for the leaning hypothesis
LEAN_SCAN_STEPS = 135        # half-degree steps across that range
LEAN_FIT = 0.004             # metres: without an exact solution, the closest tilt must be this near
# A bolt leaning on the block: measured over 751 leaning starts with the nominal camera, the solved tilt
# was 26 to 38 degrees, the lean was within 14 degrees of square to the face and the tip's centre 3 to
# 23 mm off it. No lying or standing start (2,248 of them) passed all three.
LEAN_TILT_ACCEPTED = (math.radians(20.0), math.radians(45.0))
LEAN_SQUARE_TO_FACE = math.radians(30.0)
LEAN_TIP_OFF_FACE = (-0.010, 0.045)


@dataclass(frozen=True)
class Camera:
    """A pinhole camera in the world. `rot` columns are the camera's right, up and backward axes
    (MuJoCo's convention: it looks along its -z), `focal` is in pixels."""

    eye: tuple[float, float, float]
    rot: tuple[tuple[float, float, float], ...]
    focal: float
    width: int = 640
    height: int = 360

    def ray(self, pixel) -> np.ndarray:
        """World direction of the ray through a pixel (not normalised)."""
        u, v = float(pixel[0]), float(pixel[1])
        local = np.array([(u - (self.width - 1) / 2) / self.focal, ((self.height - 1) / 2 - v) / self.focal, -1.0])
        return np.asarray(self.rot, float) @ local

    def at_height(self, pixel, z: float) -> np.ndarray:
        """The world point where the ray through a pixel crosses the horizontal plane at `z`."""
        ray = self.ray(pixel)
        if ray[2] >= -1e-6:
            raise ValueError(f"pixel {list(pixel)} does not look down at the table")
        eye = np.asarray(self.eye, float)
        return eye + ray * ((z - eye[2]) / ray[2])

    def project(self, point) -> np.ndarray:
        """The pixel where a world point appears."""
        rel = np.asarray(self.rot, float).T @ (np.asarray(point, float) - np.asarray(self.eye, float))
        return np.array([(self.width - 1) / 2 + self.focal * rel[0] / -rel[2],
                         (self.height - 1) / 2 - self.focal * rel[1] / -rel[2]])


@dataclass(frozen=True)
class BoltDrawing:
    """The dimensions of one bolt that the pose needs, in metres (from the pack's part drawing)."""

    length: float            # under the head
    head_height: float
    across_flats: float
    diameter: float          # shank

    @property
    def head_to_tip(self) -> float:
        """Distance between the two keypoints: head centre to shank end."""
        return self.length + 0.5 * self.head_height

    def head_z(self, tilt: float) -> float:
        """Height of the head keypoint above the table for an axis `tilt` radians off vertical.

        The head rests on the edge of one flat: half the head height at tilt 0 (standing on the head
        face), half the width across flats at 90 degrees (lying)."""
        return 0.5 * self.head_height * math.cos(tilt) + 0.5 * self.across_flats * math.sin(tilt)

    def tip_z(self, tilt: float) -> float:
        return self.head_z(tilt) + self.head_to_tip * math.cos(tilt)

    @property
    def lying_tilt(self) -> float:
        """Tilt of a bolt lying on its side: just past 90 degrees, because the head is wider than the
        shank, so it rests on the head's inner edge and the end of the shank with the tip low."""
        return math.pi / 2 + math.atan2(0.5 * (self.across_flats - self.diameter), self.length)

    @property
    def lying_heights(self) -> tuple[float, float]:
        """Heights of the head and tip keypoints of a bolt lying on its side."""
        dip = self.lying_tilt - math.pi / 2
        return (0.5 * self.across_flats * math.cos(dip) + 0.5 * self.head_height * math.sin(dip),
                0.5 * self.diameter * math.cos(dip))


# The pack's bolts (assets/fasteners/manifest.json), keyed by the keypoint model's part names.
DRAWINGS: dict[str, BoltDrawing] = {
    "bolt_m16x50": BoltDrawing(length=0.050, head_height=0.010, across_flats=0.024, diameter=0.016),
    "bolt_m24x70": BoltDrawing(length=0.070, head_height=0.015, across_flats=0.036, diameter=0.024),
    "bolt_m30x100": BoltDrawing(length=0.100, head_height=0.0187, across_flats=0.046, diameter=0.030),
}


@dataclass(frozen=True)
class LeanFace:
    """The vertical face a bolt can lean on: a point on it and the horizontal unit normal into it (world xy)."""

    point: tuple[float, float]
    inward: tuple[float, float]


@dataclass(frozen=True)
class BoltPose:
    """One reconstruction. `fit` is the hypothesis's own misfit in metres (see `reconstruct`)."""

    pose: str
    head: tuple[float, float, float]
    tip: tuple[float, float, float]
    tilt: float              # radians off vertical: 0 standing, just over pi/2 lying
    fit: float
    fits: dict               # the misfit of every hypothesis that was tried, for the record
    alternatives: tuple[str, ...] = ()   # other poses the same two pixels also fit, most upright first

    @property
    def axis(self) -> np.ndarray:
        """Unit vector from the head to the tip."""
        span = np.subtract(self.tip, self.head)
        return span / np.linalg.norm(span)

    def along(self, from_head: float) -> np.ndarray:
        """The point on the axis `from_head` metres from the head keypoint towards the tip."""
        return np.asarray(self.head, float) + self.axis * from_head


def _cut(camera: Camera, head_px, tip_px, drawing: BoltDrawing, tilt: float, table_z: float
         ) -> tuple[np.ndarray, np.ndarray]:
    return (camera.at_height(head_px, table_z + drawing.head_z(tilt)),
            camera.at_height(tip_px, table_z + drawing.tip_z(tilt)))


def _length_error(camera: Camera, head_px, tip_px, drawing: BoltDrawing, tilt: float, table_z: float) -> float:
    head, tip = _cut(camera, head_px, tip_px, drawing, tilt, table_z)
    return float(np.linalg.norm(tip - head)) - drawing.head_to_tip


def solve_lean(camera: Camera, head_px, tip_px, drawing: BoltDrawing, table_z: float = 0.0
               ) -> tuple[float, float] | None:
    """(tilt, misfit) of the leaning hypothesis: the tilt at which the cut points are the drawn length apart.

    An exact solution has misfit 0. If the length error never changes sign in the searched range the
    closest tilt is returned with its error; None if the pixels cannot be cut at all."""
    low, high = LEAN_TILT_RANGE
    tilts = np.linspace(low, high, LEAN_SCAN_STEPS + 1)
    try:
        errors = [_length_error(camera, head_px, tip_px, drawing, float(t), table_z) for t in tilts]
    except ValueError:
        return None
    crossings = [i for i in range(len(tilts) - 1) if errors[i] == 0.0 or errors[i] * errors[i + 1] < 0]
    if not crossings:
        best = int(np.argmin(np.abs(errors)))
        return float(tilts[best]), abs(float(errors[best]))
    # More than one crossing is possible; the one nearest the middle of the accepted leaning tilts is kept.
    middle = 0.5 * sum(LEAN_TILT_ACCEPTED)
    first = min(crossings, key=lambda i: abs(float(tilts[i]) - middle))
    a, b, fa = float(tilts[first]), float(tilts[first + 1]), errors[first]
    for _ in range(40):
        mid = 0.5 * (a + b)
        fm = _length_error(camera, head_px, tip_px, drawing, mid, table_z)
        if fa * fm <= 0:
            b = mid
        else:
            a, fa = mid, fm
    return 0.5 * (a + b), 0.0


def lean_accepted(head: np.ndarray, tip: np.ndarray, tilt: float, face: LeanFace | None) -> bool:
    """Is this solved lean a bolt resting on the block: a plausible tilt, square to the face, tip on it?"""
    if not LEAN_TILT_ACCEPTED[0] <= tilt <= LEAN_TILT_ACCEPTED[1]:
        return False
    if face is None:
        return True
    inward = np.asarray(face.inward, float)
    lean = (tip - head)[:2]
    square = float(lean @ inward) / float(np.linalg.norm(lean)) >= math.cos(LEAN_SQUARE_TO_FACE)
    off_face = float((np.asarray(face.point, float) - tip[:2]) @ inward)
    return square and LEAN_TIP_OFF_FACE[0] <= off_face <= LEAN_TIP_OFF_FACE[1]


def reconstruct(camera: Camera, head_px, tip_px, drawing: BoltDrawing, table_z: float = 0.0,
                lean_face: LeanFace | None = None) -> BoltPose:
    """The bolt's head and tip in the world, and which way it rests.

    Misfits, all in metres:
      lying     how far the two points, cut at their lying heights, are from the drawn length apart
      standing  how far the tip, cut at its standing height, is from straight above the head
      leaning   0 when a tilt reproduces the drawn length, else the closest length error

    Order: leaning when the solved lean passes `lean_accepted` (with `lean_face`, no other start pose
    does); else standing when it fits; else lying. One camera cannot always tell a standing bolt from
    a lying one that points away from the lens, so when both fit standing is returned and lying is
    listed in `alternatives`: a grasp at standing height leaves a lying bolt untouched, so the caller
    can try the upright pose first and fall back. Raises ValueError when nothing fits."""
    fits: dict[str, float] = {}
    head_z, tip_z = drawing.lying_heights
    lying_head, lying_tip = camera.at_height(head_px, table_z + head_z), camera.at_height(tip_px, table_z + tip_z)
    fits[LYING] = abs(float(np.linalg.norm(lying_tip - lying_head)) - drawing.head_to_tip)
    standing_head, standing_tip = _cut(camera, head_px, tip_px, drawing, 0.0, table_z)
    fits[STANDING] = float(np.linalg.norm((standing_tip - standing_head)[:2]))
    lean = solve_lean(camera, head_px, tip_px, drawing, table_z)
    if lean is not None:
        fits[LEANING] = lean[1]
    rounded = {name: round(value, 5) for name, value in fits.items()}
    lying_fits = fits[LYING] <= LYING_FIT
    also_lying = (LYING,) if lying_fits else ()

    def result(pose: str, head: np.ndarray, tip: np.ndarray, tilt: float, alternatives: tuple[str, ...]) -> BoltPose:
        return BoltPose(pose, tuple(float(v) for v in head), tuple(float(v) for v in tip), float(tilt),
                        fits[pose], rounded, alternatives)

    if lean is not None and lean[1] <= LEAN_FIT:
        head, tip = _cut(camera, head_px, tip_px, drawing, lean[0], table_z)
        if lean_accepted(head, tip, lean[0], lean_face):
            if lean_face is not None or not (lying_fits or fits[STANDING] <= STANDING_FIT):
                return result(LEANING, head, tip, lean[0], also_lying)
    if fits[STANDING] <= STANDING_FIT:
        # Both pixels say where the bolt stands; take the middle, with the tip drawn straight above the head.
        xy = 0.5 * (standing_head[:2] + standing_tip[:2])
        return result(STANDING, np.array([*xy, standing_head[2]]), np.array([*xy, standing_tip[2]]), 0.0, also_lying)
    if lying_fits:
        return result(LYING, lying_head, lying_tip, drawing.lying_tilt, ())
    raise ValueError(f"the head and tip pixels fit no resting pose of this bolt (misfit in metres: {rounded})")
