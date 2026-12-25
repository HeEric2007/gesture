"""Detect the BMW-style gesture of circling a pointed index finger."""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from gesture.poses import is_pointing, palm_size

INDEX_TIP = 8

# Distances are in palm lengths, angles in degrees, times in seconds.
WINDOWS = (0.5, 0.8, 1.4, 2.2, 3.2)  # short ones suit fast circles, long ones slow
START_TURN = 450  # turning needed before the spin counts
REVERSE_TURN = 200  # turning the other way needed to change direction
KEEP_TURN = 90  # turning that must stay visible once it has started
MIN_RADIUS, MAX_RADIUS = 0.08, 2.0
MAX_ERROR = 0.3  # how far the path may stray from a circle, as a share of its radius
START_ERROR = 0.22  # the same, before starting
SURE_TURN, SURE_RADIUS = 720, 1.0  # if it may be a pinch: twice around, smaller than a drag
START_ROUNDNESS = 0.5  # height against width; waves and swipes are flatter
MAX_STRAY = 0.45  # a point this far off the circle is a tracking glitch
MAX_SIDESTEP = 0.6  # so is a point this far from the middle of its neighbors
MAX_NEIGHBOR_TIME = 0.1
MAX_GLITCHES = 0.25  # share of the points that may be glitches
MIN_CONSISTENCY = 0.8  # how much of the turning must go the same way
MAX_JUMP = 2.5  # a longer move between frames is a tracking mistake
POSE_TIME = 1.0  # judge the pose over this long, since single frames are misread
POSE_SHARE = 0.4  # share of those frames that must look like pointing
LOST_GRACE = 0.6  # keep going this long if the hand is lost
CIRCLE_GRACE = 0.5  # keep going this long if the path stops looking round
IDLE_TIME = 0.4  # stop when the finger has barely moved for this long


@dataclass(frozen=True)
class Arc:
    center: np.ndarray
    radius: float
    turn: float  # clockwise is positive
    speed: float  # degrees per second
    error: float  # average distance from the circle, as a share of its radius
    roundness: float  # 1 for a circle, 0 for a line


def _wrap(degrees):
    return (degrees + 180) % 360 - 180


def _angles(spokes: np.ndarray) -> np.ndarray:
    # Image y points down, which makes clockwise positive.
    return np.degrees(np.arctan2(spokes[..., 1], spokes[..., 0]))


def _fit_circle(path: np.ndarray) -> tuple[np.ndarray, float] | None:
    middle = path.mean(axis=0)
    local = path - middle
    # Least squares for x^2 + y^2 = 2ax + 2by + c, with (a, b) the center.
    terms = np.column_stack((2 * local, np.ones(len(local))))
    (a, b, c), _, rank, _ = np.linalg.lstsq(terms, (local**2).sum(axis=1), rcond=None)
    radius = math.sqrt(max(c + a * a + b * b, 0))
    if rank < 3 or not MIN_RADIUS <= radius <= MAX_RADIUS:
        return None
    return middle + (a, b), radius


def _find_jumps(times: np.ndarray, path: np.ndarray) -> np.ndarray:
    """Return how far each point is from the middle of its neighbors."""
    jumps = np.zeros(len(path))
    jumps[1:-1] = np.linalg.norm(path[1:-1] - (path[:-2] + path[2:]) / 2, axis=1)
    # After lost frames, neighbors are too far apart to judge by.
    jumps[1:-1][times[2:] - times[:-2] > MAX_NEIGHBOR_TIME] = 0
    # A glitch also pulls its neighbors out of line, so keep only the worst point.
    worst = np.ones(len(path), bool)
    worst[1:] &= jumps[1:] >= jumps[:-1]
    worst[:-1] &= jumps[:-1] >= jumps[1:]
    return np.where(worst, jumps, 0)


def fit_arc(times: np.ndarray, path: np.ndarray) -> Arc | None:
    """Fit a circle to a path, or return None if the path is not round."""
    kept = np.ones(len(path), bool)
    jumps = _find_jumps(times, path)
    for _ in range(3):  # drop glitches, then fit again without them
        fit = _fit_circle(path[kept])
        if fit is None:
            return None
        center, radius = fit
        strays = np.abs(np.linalg.norm(path - center, axis=1) - radius) / radius
        good = (strays < MAX_STRAY) & (jumps < MAX_SIDESTEP * radius)
        if good.sum() < max(6, (1 - MAX_GLITCHES) * len(path)):
            return None
        if (good == kept).all():
            break
        kept = good
    error = math.sqrt((strays[kept] ** 2).mean())
    if error > MAX_ERROR:
        return None
    turns = _wrap(np.diff(_angles(path[kept] - center)))
    turn = float(turns.sum())
    if abs(turn) < MIN_CONSISTENCY * np.abs(turns).sum():
        return None
    duration = times[kept][-1] - times[kept][0]
    narrow, wide = np.linalg.eigvalsh(np.cov(path[kept].T))
    roundness = math.sqrt(max(narrow, 0) / wide)
    return Arc(center, radius, turn, turn / duration, error, roundness)


def _is_clear_circle(arc: Arc) -> bool:
    return (
        abs(arc.turn) >= START_TURN
        and arc.error <= START_ERROR
        and arc.roundness >= START_ROUNDNESS
    )


def _is_sure_circle(arc: Arc) -> bool:
    return _is_clear_circle(arc) and abs(arc.turn) >= SURE_TURN and arc.radius <= SURE_RADIUS


class SpinDetector:
    """Looks for circles in the recent path of the fingertip.

    Judging the whole path, not each movement, means that a blurry, misread, or
    missing frame does not throw away the circle so far.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.active = False
        self.pointing = False
        self.progress = 0.0  # toward starting, -1 to 1; negative is counterclockwise
        self._raw: np.ndarray | None = None
        self._position = np.zeros(2)
        self._path: deque[tuple[float, np.ndarray]] = deque()
        self._poses: deque[tuple[float, bool]] = deque()
        self._seen_at = -math.inf

    def _stop(self) -> None:
        self.active = False
        self.progress = 0.0
        self._path.clear()

    def update(self, points: np.ndarray | None, now: float, pinching: bool = False) -> float:
        """Return the degrees turned since the last frame; clockwise is positive.

        While `pinching`, only a very clear circle starts a spin.
        """
        if points is None:
            if now - self._seen_at > LOST_GRACE:
                self.reset()
            return 0.0
        self._seen_at = now

        self._poses.append((now, is_pointing(points)))
        while now - self._poses[0][0] > POSE_TIME:
            self._poses.popleft()
        share = sum(match for _, match in self._poses) / len(self._poses)
        self.pointing = share >= (POSE_SHARE / 2 if self.pointing else POSE_SHARE)

        # Scale each movement, not the position, so palm jitter adds no movement.
        tip = points[INDEX_TIP, :2]
        if self._raw is not None:
            move = (tip - self._raw) / palm_size(points)
            if np.linalg.norm(move) < MAX_JUMP:
                self._position = self._position + move
        self._raw = tip.copy()
        self._path.append((now, self._position))
        while now - self._path[0][0] > WINDOWS[-1]:
            self._path.popleft()

        if not self.pointing:
            self.active = False
            self.progress = 0.0
            return 0.0
        arcs = self._find_arcs(now)
        if self.active:
            return self._follow(arcs, now)
        best = max(arcs, key=lambda arc: abs(arc.turn), default=None)
        self.progress = max(-1.0, min(1.0, best.turn / START_TURN)) if best else 0.0
        clear = next(filter(_is_sure_circle if pinching else _is_clear_circle, arcs), None)
        if clear and not self._idle(clear, now):
            self.active = True
            self._start(clear, now)
        return 0.0

    def _find_arcs(self, now: float) -> list[Arc]:
        """Return the arcs seen in the recent time windows, shortest window first."""
        times = np.array([time for time, _ in self._path])
        path = np.array([position for _, position in self._path])
        arcs = []
        for window in WINDOWS:
            recent = times >= now - window
            if recent.sum() >= 6 and (arc := fit_arc(times[recent], path[recent])):
                arcs.append(arc)
            if recent.all():
                break  # longer windows would see the same path
        return arcs

    def _start(self, arc: Arc, now: float) -> None:
        """Begin counting in the direction of the given arc."""
        self._arc = arc
        self._round_at = now
        self._angle = float(_angles(self._path[-1][1] - arc.center))
        self._angle_at = now
        self._turned = 0.0
        self._counted = 0.0

    def _follow(self, arcs: list[Arc], now: float) -> float:
        direction = math.copysign(1, self._arc.turn)
        for arc in arcs:
            if arc.turn * direction <= -REVERSE_TURN:
                self._start(arc, now)
                return 0.0
        same_way = (arc for arc in arcs if arc.turn * direction >= KEEP_TURN)
        if arc := next(same_way, None):
            self._arc = arc
            self._round_at = now
        arc = self._arc
        if self._idle(arc, now) or now - self._round_at > CIRCLE_GRACE:
            self._stop()
            return 0.0

        spoke = self._path[-1][1] - arc.center
        if abs(np.linalg.norm(spoke) / arc.radius - 1) > MAX_STRAY:
            return 0.0  # a glitch; the next good frame makes up the difference
        # Expect the current speed, so gaps of half a circle are not misjudged.
        expected = arc.speed * (now - self._angle_at)
        angle = float(_angles(spoke))
        self._turned += expected + _wrap(angle - self._angle - expected)
        self._angle, self._angle_at = angle, now
        # Count only new progress, so jitter never moves the volume the wrong way.
        gained = max(0.0, self._turned * direction - self._counted)
        self._counted += gained
        return gained * direction

    def _idle(self, arc: Arc, now: float) -> bool:
        recent = np.array([position for time, position in self._path if now - time <= IDLE_TIME])
        if len(recent) < 3:
            return False  # just back from lost frames
        return float(np.ptp(recent, axis=0).max()) < 0.3 * arc.radius
