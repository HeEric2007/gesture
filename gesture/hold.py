"""Detect hand shapes that are held still for a moment."""

import math
from collections.abc import Callable

import numpy as np

from gesture.poses import palm_size

GRACE = 0.12  # seconds of misread shape to ignore
REARM = 0.5  # the shape must be gone this long before it can count again
RELEASE_FRAMES = 2  # or clearly released for this many frames
MAX_MOVE = 0.45  # how far a held hand may drift, in palm lengths


class HoldDetector:
    """Counts a shape once per hold, however long it is held."""

    def __init__(
        self,
        shape: Callable[[np.ndarray], bool],
        seconds: float,
        released: Callable[[np.ndarray], bool] | None = None,
        max_move: float = MAX_MOVE,
    ) -> None:
        """`released` tells a deliberate change of shape from a misread frame."""
        self._shape = shape
        self._released = released
        self._max_move = max_move
        self.seconds = seconds
        self.reset()

    def reset(self) -> None:
        self.progress = 0.0  # share of the hold done, 0 when idle or already counted
        self._start: float | None = None
        self._matched_at = -math.inf
        self._pose = np.zeros((21, 2))  # where the hand was when the hold began
        self._counted = False
        self._releases = 0

    def update(self, points: np.ndarray | None, now: float) -> bool:
        """Return True once the shape has been held for long enough."""
        away = now - self._matched_at
        if away > REARM:
            self._counted = False
        if points is not None and self._released:
            self._releases = self._releases + 1 if self._released(points) else 0
            if self._releases >= RELEASE_FRAMES:
                self._start, self.progress, self._counted = None, 0.0, False
        if points is None or not self._shape(points):
            if away > GRACE:
                self._start, self.progress = None, 0.0
            return False

        self._matched_at = now
        moves = np.linalg.norm(points[:, :2] - self._pose, axis=1)
        moved = np.median(moves) > self._max_move * palm_size(points)
        if self._start is None or away > GRACE or moved:
            self._start, self._pose = now, points[:, :2].copy()
        if self._counted:
            return False
        self.progress = min((now - self._start) / self.seconds, 1.0)
        if self.progress < 1:
            return False
        self._counted, self.progress = True, 0.0
        return True
