"""Detect hand shapes that are held still for a moment."""

import math
from collections.abc import Callable

import numpy as np

from gesture.poses import palm_size

GRACE = 0.12  # seconds of misread shape to ignore
REARM = 0.5  # the shape must be gone this long before it can count again
MAX_MOVE = 0.45  # how far a held hand may drift, in palm lengths


class HoldDetector:
    """Counts a shape once per hold, however long it is held."""

    def __init__(self, shape: Callable[[np.ndarray], bool], seconds: float) -> None:
        self._shape = shape
        self._seconds = seconds
        self.reset()

    def reset(self) -> None:
        self.progress = 0.0  # share of the hold done, 0 when idle or already counted
        self._start: float | None = None
        self._matched_at = -math.inf
        self._place = np.zeros(2)
        self._counted = False

    def update(self, points: np.ndarray | None, now: float) -> bool:
        """Return True once the shape has been held for long enough."""
        away = now - self._matched_at
        if away > REARM:
            self._counted = False
        if points is None or not self._shape(points):
            if away > GRACE:
                self._start, self.progress = None, 0.0
            return False

        self._matched_at = now
        place = np.median(points[:, :2], axis=0)
        moved = np.linalg.norm(place - self._place) > MAX_MOVE * palm_size(points)
        if self._start is None or away > GRACE or moved:
            self._start, self._place = now, place
        if self._counted:
            return False
        self.progress = min((now - self._start) / self._seconds, 1.0)
        if self.progress < 1:
            return False
        self._counted, self.progress = True, 0.0
        return True
