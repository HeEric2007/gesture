"""Detect pinching the thumb and index finger together and dragging sideways."""

import math

import numpy as np

from gesture.poses import INDEX_TIP, THUMB_TIP, is_index_folded, palm_size

# Distances are in palm lengths and times in seconds.
CLOSE = 0.25  # fingertips this near each other start a pinch
OPEN = 0.4  # and this far apart end it
START_TIME = 0.1  # pinched for this long, since single frames are misread
END_TIME = 0.1
LOST_TIME = 0.4  # a fast drag can blur the hand out of sight for this long
DRAG = 0.6  # how far to drag


class PinchDetector:
    """Counts one drag per pinch, so moving the open hand back never counts."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.active = False
        self.counted = False
        self._since: float | None = None  # when the fingertips came together
        self._pinched_at = -math.inf
        self._seen_at = -math.inf
        self._start = np.zeros(2)

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a drag to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            if now - self._seen_at > LOST_TIME:
                self.reset()
            return 0
        hidden = now - self._seen_at if self._since is not None else 0
        self._seen_at = now
        size = palm_size(points)
        gap = np.linalg.norm(points[THUMB_TIP, :2] - points[INDEX_TIP, :2]) / size
        limit = OPEN if self.active else CLOSE
        if gap > limit or (not self.active and is_index_folded(points)):
            # Time out of sight is not time with the fingers apart.
            if not self.active or now - self._pinched_at - hidden > END_TIME:
                self.reset()
                self._seen_at = now
            return 0

        if not self.active and hidden > END_TIME:
            self._since = None  # a pinch must be seen starting
        self._pinched_at = now
        place = points[[THUMB_TIP, INDEX_TIP], :2].mean(axis=0)
        if self._since is None:
            self._since, self._start = now, place
        if now - self._since < START_TIME:
            return 0
        self.active = True
        across, down = (place - self._start) / size
        if self.counted or abs(across) < DRAG or abs(down) > abs(across):
            return 0
        self.counted = True
        return 1 if across > 0 else -1
