"""Detect the BMW-style gesture of circling a pointed index finger."""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from gesture.filters import OneEuroFilter
from gesture.poses import is_pointing, palm_size

INDEX_TIP = 8

# Distances are in palm lengths, angles in degrees, times in seconds.
WINDOWS = (0.8, 1.4, 2.2, 3.2)  # short ones suit fast circles, long ones slow
START_TURN = 380  # turning needed before the spin counts
KEEP_TURN = 90  # turning that must stay visible once it has started
MIN_RADIUS, MAX_RADIUS = 0.08, 2.0
MAX_ERROR = 0.3  # how far the path may stray from a circle, as a share of its radius
MIN_CONSISTENCY = 0.8  # how much of the turning must go the same way
MAX_JUMP = 1.2  # a longer move between frames is a tracking mistake
POSE_GRACE = 0.6  # keep going this long if the hand or pose is lost
CIRCLE_GRACE = 0.6  # keep going this long if the path stops looking round
IDLE_TIME = 0.4  # stop when the finger has barely moved for this long


@dataclass(frozen=True)
class Arc:
    center: np.ndarray
    radius: float
    turn: float  # clockwise is positive


def _wrap(degrees):
    return (degrees + 180) % 360 - 180


def _fit_circle(path: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Return the center, radius, and error as a share of the radius."""
    # Least squares for x^2 + y^2 = 2ax + 2by + c, with (a, b) the center.
    terms = np.column_stack((2 * path, np.ones(len(path))))
    (a, b, c), _, rank, _ = np.linalg.lstsq(terms, (path**2).sum(axis=1), rcond=None)
    radius = math.sqrt(max(c + a * a + b * b, 0))
    if rank < 3 or radius == 0:
        return np.zeros(2), 0.0, math.inf
    center = np.array((a, b))
    strays = np.linalg.norm(path - center, axis=1) - radius
    return center, radius, float(np.sqrt((strays**2).mean()) / radius)


def fit_arc(path: np.ndarray) -> Arc | None:
    """Fit a circle to a path, or return None if the path is not round."""
    middle = path.mean(axis=0)
    local = path - middle
    center, radius, error = _fit_circle(local)
    if not MIN_RADIUS <= radius <= MAX_RADIUS or error > MAX_ERROR:
        return None
    spokes = local - center
    # Image y points down, which makes clockwise positive.
    turns = _wrap(np.diff(np.degrees(np.arctan2(spokes[:, 1], spokes[:, 0]))))
    if abs(turns.sum()) < MIN_CONSISTENCY * np.abs(turns).sum():
        return None
    return Arc(middle + center, radius, float(turns.sum()))


class SpinDetector:
    """Looks for circles in the recent path of the fingertip.

    Judging the whole path, not each movement, means that a blurry or missing
    frame does not throw away the circle so far.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.active = False
        self.pointing = False
        self.progress = 0.0  # toward starting, -1 to 1; negative is counterclockwise
        self._filter = OneEuroFilter(min_cutoff=4.0)
        self._raw: np.ndarray | None = None
        self._position = np.zeros(2)
        self._latest: deque[np.ndarray] = deque(maxlen=3)
        self._path: deque[tuple[float, np.ndarray]] = deque()
        self._arc: Arc | None = None
        self._pointing_at = -math.inf
        self._round_at = -math.inf

    def _stop(self) -> None:
        self.active = False
        self.progress = 0.0
        self._arc = None
        self._path.clear()

    def update(self, points: np.ndarray | None, now: float) -> float:
        """Return the degrees turned since the last frame; clockwise is positive."""
        if points is None or not is_pointing(points, already=self.pointing):
            if now - self._pointing_at > POSE_GRACE:
                self.reset()
            return 0.0
        self.pointing = True
        self._pointing_at = now

        # Scale each movement, not the position, so palm jitter adds no movement.
        tip = points[INDEX_TIP, :2]
        if self._raw is not None:
            move = (tip - self._raw) / palm_size(points)
            if np.linalg.norm(move) < MAX_JUMP:
                self._position = self._position + move
        self._raw = tip.copy()
        # The median of three frames drops a fingertip glitch that lasts one frame.
        self._latest.append(self._position)
        steady = np.median(self._latest, axis=0)
        self._path.append((now, self._filter(steady, now)))
        while now - self._path[0][0] > WINDOWS[-1]:
            self._path.popleft()

        arc = self._find_arc(now)
        if self.active:
            return self._follow(arc, now)
        self.progress = max(-1.0, min(1.0, arc.turn / START_TURN)) if arc else 0.0
        if arc and abs(arc.turn) >= START_TURN and not self._idle(arc, now):
            self.active = True
            self._arc = arc
            self._round_at = now
        return 0.0

    def _find_arc(self, now: float) -> Arc | None:
        """Return the arc with the most turning among the recent time windows."""
        times = np.array([time for time, _ in self._path])
        path = np.array([position for _, position in self._path])
        best = None
        for window in WINDOWS:
            recent = path[times >= now - window]
            if len(recent) < 6:
                continue
            arc = fit_arc(recent)
            if arc and (best is None or abs(arc.turn) > abs(best.turn)):
                best = arc
            if len(recent) == len(path):
                break  # longer windows would see the same path
        return best

    def _follow(self, arc: Arc | None, now: float) -> float:
        if arc and abs(arc.turn) >= KEEP_TURN:
            self._arc = arc
            self._round_at = now
        if self._idle(self._arc, now) or now - self._round_at > CIRCLE_GRACE:
            self._stop()
            return 0.0
        before, after = (self._path[i][1] - self._arc.center for i in (-2, -1))
        return _wrap(
            math.degrees(math.atan2(after[1], after[0]) - math.atan2(before[1], before[0]))
        )

    def _idle(self, arc: Arc, now: float) -> bool:
        recent = np.array([position for time, position in self._path if now - time <= IDLE_TIME])
        if len(recent) < 3:
            return False  # just back from lost frames
        return float(np.ptp(recent, axis=0).max()) < 0.3 * arc.radius
