"""Detect a finger snap: the middle finger slips off the thumb down to the palm."""

import math

import numpy as np

from gesture.poses import INDEX, MIDDLE, THUMB_TIP, fingertip_reach, palm_size, straightness

# Distances are in palm lengths and times in seconds.
NEAR = 0.7  # the thumb and middle fingertips are about this close before a snap
READY_REACH = 1.15  # with the middle finger at least this far out
RING_REACH = 1.2  # and the ring finger no further than this
READY_FRAMES = 3  # in a row, since single frames are misread
SNAP_TIME = 0.17  # the finger must come down this quickly
DROP = 0.35  # how far it must come down
APART = 0.3  # the thumb no longer touches it, unlike when pointing with a relaxed hand
INDEX_LEAD = 0.3  # the index finger stays out, unlike when making a fist
COOLDOWN = 0.2
SETTLE_TIME = 0.6  # afterwards the hand looks like it is pointing or pinching


class SnapDetector:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ready = False  # the thumb and middle finger are pressed together
        self.snapped = False  # just now, so the hand is still settling
        self._frames = 0  # how many in a row were ready
        self._ready_at = self._snapped_at = -math.inf
        self._reach = 0.0  # of the middle finger when last ready

    def update(self, points: np.ndarray | None, now: float) -> bool:
        """Return True when the fingers snap."""
        snapped = points is not None and self._is_snap(points, now)
        if snapped:
            self._snapped_at = now
        self.snapped = now - self._snapped_at < SETTLE_TIME
        self.ready = self._frames >= READY_FRAMES and now - self._ready_at < SNAP_TIME
        return snapped

    def _is_snap(self, points: np.ndarray, now: float) -> bool:
        index, middle, ring, _ = fingertip_reach(points)
        bend = straightness(points, MIDDLE)
        gap = np.linalg.norm(points[THUMB_TIP, :2] - points[MIDDLE + 3, :2]) / palm_size(points)
        if middle > READY_REACH and bend > 0.4:
            if gap > NEAR or ring > RING_REACH:
                self._frames = 0
                return False
            self._frames += 1
            self._ready_at, self._reach = now, middle
            return False
        if now - self._ready_at > SNAP_TIME:
            self._frames = 0
        if self._reach - middle < DROP or bend > 0.1:
            return False  # not down yet
        frames, self._frames = self._frames, 0
        return bool(
            frames >= READY_FRAMES
            and now - self._snapped_at > COOLDOWN
            and gap > APART
            and index - middle > INDEX_LEAD
            and straightness(points, INDEX) > 0.3
            and ring < RING_REACH
        )
