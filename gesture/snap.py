"""Detect a finger snap: the middle finger slips off the thumb down to the palm."""

import math
from collections import deque

import numpy as np

from gesture.poses import MIDDLE, THUMB_TIP, fingertip_reach, palm_size, straightness

# Distances are in palm lengths and times in seconds.
NEAR = 0.7  # the thumb and middle fingertips are about this close before a snap
READY_REACH = 1.15  # with the middle finger at least this far out
RING_REACH = 1.2  # and the ring finger no further than this
READY_TIME, READY_FRAMES = 0.4, 3  # seen this many times lately, as single frames are misread
SNAP_TIME = 0.14  # the finger must come down this quickly
DROP = 0.35  # how far it must come down
APART = 0.36  # the thumb no longer touches it, unlike when pointing with a relaxed hand
BEND = 0.35  # and how much less straight it must get
INDEX_LEAD = 0.3  # the index finger stays out, unlike when making a fist
COOLDOWN = 0.2
SETTLE_TIME = 0.6  # afterwards the hand looks like it is pointing or pinching


class SnapDetector:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ready = False  # the thumb and middle finger are pressed together
        self.snapped = False  # just now, so the hand is still settling
        # Times when the hand was ready, with the reach and straightness of the middle finger.
        self._ready: deque[tuple[float, float, float]] = deque()
        self._snapped_at = -math.inf

    def update(self, points: np.ndarray | None, now: float) -> bool:
        """Return True when the fingers snap."""
        while self._ready and now - self._ready[0][0] > READY_TIME:
            self._ready.popleft()
        snapped = points is not None and self._is_snap(points, now)
        if snapped:
            self._snapped_at = now
        self.snapped = now - self._snapped_at < SETTLE_TIME
        self.ready = len(self._ready) >= READY_FRAMES
        return snapped

    def _is_snap(self, points: np.ndarray, now: float) -> bool:
        index, middle, ring, _ = fingertip_reach(points)
        bend = straightness(points, MIDDLE)
        gap = np.linalg.norm(points[THUMB_TIP, :2] - points[MIDDLE + 3, :2]) / palm_size(points)
        if middle > READY_REACH and bend > 0.4:
            if gap < NEAR and ring < RING_REACH:
                self._ready.append((now, middle, bend))
            return False
        if not self._ready:
            return False
        ready_at, ready_reach, ready_bend = self._ready[-1]
        if ready_reach - middle < DROP or ready_bend - bend < BEND or gap < APART:
            return False  # not down yet
        frames = len(self._ready)
        self._ready.clear()  # it is down, so an earlier position no longer counts
        return bool(
            frames >= READY_FRAMES
            and now - ready_at < SNAP_TIME
            and now - self._snapped_at > COOLDOWN
            and index - middle > INDEX_LEAD
            and ring < RING_REACH
        )
