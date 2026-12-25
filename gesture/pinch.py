"""Detect pinching the thumb and index finger together and dragging sideways."""

import math
from collections import deque

import numpy as np

from gesture.poses import INDEX_TIP, THUMB_TIP, fingertip_reach, palm_size

# Distances are in palm lengths and times in seconds.
CLOSE = 0.25  # fingertips this near each other start a pinch
OPEN = 0.5  # and this far apart end it, since a moving hand is often misread
REOPEN = 0.3  # after a drag has counted, opening a little is enough
MIN_REACH = 0.85  # closer to the wrist than this, the index finger is in a fist
MIN_LEAD = 0.28  # how far the index finger must stick out past curled fingers
OPEN_REACH = 1.5  # or the other fingers must be this far out
START_TIME = 0.1  # pinched for this long, since single frames are misread
END_TIME = 0.12
REOPEN_TIME = 0.03
LOST_TIME = 0.4  # a fast drag can blur the hand out of sight for this long
DRAG = 0.6  # how far to drag
BACK = 0.3  # how far to come back before the same direction counts again
SIZE_FRAMES = 25  # the palm looks shorter as it turns, so use its usual size


class PinchDetector:
    """Counts one drag per pinch, so moving the open hand back never counts."""

    def __init__(self) -> None:
        self._sizes: deque[float] = deque(maxlen=SIZE_FRAMES)
        self.reset()

    def reset(self) -> None:
        self._end()
        self._seen_at = -math.inf
        self._touched: np.ndarray | None = None  # where the fingertips met
        self._last = 0  # direction of the last drag, until the hand comes back
        self._furthest = 0.0

    def _end(self) -> None:
        self.active = False
        self.counted = False
        self._since: float | None = None  # when the fingertips came together
        self._pinched_at = -math.inf
        self._start = np.zeros(2)

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a drag to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            if now - self._seen_at > LOST_TIME:
                self.reset()
            return 0
        hidden = now - self._seen_at
        self._seen_at = now
        self._sizes.append(palm_size(points))
        size = float(np.median(self._sizes))
        place = points[[THUMB_TIP, INDEX_TIP], :2].mean(axis=0)
        self._follow_back(float(place[0]), size)

        gap = np.linalg.norm(points[THUMB_TIP, :2] - points[INDEX_TIP, :2]) / palm_size(points)
        if gap > CLOSE or hidden > END_TIME:
            self._touched = None
        if gap < CLOSE and self._touched is None:
            self._touched = place
        if not self._is_pinched(points, gap):
            allowed = REOPEN_TIME if self.counted else END_TIME
            # Time out of sight is not time with the fingers apart.
            if not self.active or now - self._pinched_at - hidden > allowed:
                self._end()
            return 0
        if not self.active and hidden > END_TIME:
            self._since = None  # a pinch must be seen starting
        self._pinched_at = now
        if self._since is None:
            # The other fingers may curl late, so measure from where the tips first met.
            self._since = now
            self._start = place if self._touched is None else self._touched
        if now - self._since < START_TIME:
            return 0
        self.active = True

        across, down = (place - self._start) / size
        direction = 1 if across > 0 else -1
        if self.counted or abs(across) < DRAG or abs(down) > abs(across):
            return 0
        if direction == self._last:  # the same drag, after a misread opening
            return 0
        self.counted = True
        self._last, self._furthest = direction, float(place[0])
        return direction

    def _is_pinched(self, points: np.ndarray, gap: float) -> bool:
        if self.active:
            return gap < (REOPEN if self.counted else OPEN)
        index, *others = fingertip_reach(points)
        shaped = index - max(others) > MIN_LEAD or min(others) > OPEN_REACH
        return bool(gap < CLOSE and index > MIN_REACH and shaped)

    def _follow_back(self, x: float, size: float) -> None:
        """Allow the same direction again once the hand has come back a little."""
        if not self._last:
            return
        if (x - self._furthest) * self._last > 0:
            self._furthest = x
        elif abs(x - self._furthest) > BACK * size:
            self._last = 0
