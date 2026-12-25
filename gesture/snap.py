"""Detect a finger snap: the middle finger slips off the thumb down to the palm."""

import math
from collections import deque

import numpy as np

from gesture.poses import MIDDLE, THUMB_TIP, fingertip_reach, palm_size

# Distances are in palm lengths and times in seconds.
TOUCH = 0.38  # the thumb and middle fingertips this close are ready to snap
READY_REACH = 1.15  # with the middle finger at least this far out
READY_TIME, READY_FRAMES = 0.4, 3  # seen this many times lately, as single frames are misread
SNAP_TIME = 0.17  # the finger must come down this quickly
DROP = 0.4  # how far it must come down
APART = 0.4  # and how far from the thumb it must end
INDEX_LEAD = 0.3  # the index finger stays out, unlike when making a fist
COOLDOWN = 0.35
SETTLE_TIME = 0.6  # afterwards the hand looks like it is pointing or pinching


class SnapDetector:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ready = False  # the thumb and middle finger are pressed together
        self.snapped = False  # just now, so the hand is still settling
        self._ready: deque[tuple[float, float]] = deque()  # time and middle finger reach
        self._snapped_at = -math.inf

    def update(self, points: np.ndarray | None, now: float) -> bool:
        """Return True when the fingers snap."""
        while self._ready and now - self._ready[0][0] > READY_TIME:
            self._ready.popleft()
        snapped = points is not None and self._is_snap(points, now)
        if snapped:
            self._snapped_at = now
            self._ready.clear()
        self.snapped = now - self._snapped_at < SETTLE_TIME
        self.ready = len(self._ready) >= READY_FRAMES
        return snapped

    def _is_snap(self, points: np.ndarray, now: float) -> bool:
        index, middle = fingertip_reach(points)[:2]
        gap = np.linalg.norm(points[THUMB_TIP, :2] - points[MIDDLE + 3, :2]) / palm_size(points)
        if gap < TOUCH and middle > READY_REACH:
            self._ready.append((now, middle))
            return False
        if len(self._ready) < READY_FRAMES or now - self._snapped_at < COOLDOWN:
            return False
        ready_at, reach = self._ready[-1]
        return bool(
            now - ready_at < SNAP_TIME
            and reach - middle > DROP
            and gap > APART
            and index - middle > INDEX_LEAD
        )
