"""Detect sideways swipes with the index and middle fingers out."""

import math
from collections import deque

import numpy as np

from gesture.motion import HandPath
from gesture.poses import is_two_fingers

# Distances are in palm lengths and times in seconds.
COOLDOWN = 0.55
POSE_FRAMES = 15  # judge the pose over this many, since single frames are misread
POSE_MATCHES = 0.5  # share of those that must match
MIN_MATCHES = 6
CALM_TIME, CALM_SPREAD = 0.15, 0.2  # hold about this still before the first swipe
HOME_RANGE = 0.45  # how close to the start counts as having come back
HOME_TIME = 2.0  # after this long, the hand is no longer expected back
VANISH_DISTANCE = 0.2  # movement needed before the hand vanishes
POSE_MEMORY = 0.25  # blur can hide the pose just before the hand vanishes
RESET_TIME = 1.0  # forget everything if the hand is gone this long


class SwipeDetector:
    """Remembers where a swipe started, so bringing the hand back does not count."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ready = False
        self._path = HandPath()
        self._poses: deque[bool] = deque(maxlen=POSE_FRAMES)
        self._pose_at = -math.inf
        self._seen_at = -math.inf
        self._swiped_at = -math.inf
        self._last = 0  # direction of the last swipe while the hand is away from home
        self._home = np.zeros(2)

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a swipe to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            return self._lost(now)
        self._seen_at = now
        self._path.add(points, now)
        self._poses.append(is_two_fingers(points))
        matches = sum(self._poses)
        if matches < max(MIN_MATCHES, POSE_MATCHES * len(self._poses)):
            self.ready = False
            self._last = 0
            return 0
        self._pose_at = now
        if not self.ready:
            self.ready = self._path.spread(CALM_TIME) < CALM_SPREAD
            return 0

        self._check_home(now)
        if now - self._swiped_at < COOLDOWN:
            return 0
        if not self._path:
            return 0
        for direction in self._allowed():
            origin = self._path.quick_move(direction)
            if origin is not None:
                return self._count(direction, origin, now)
        return 0

    def _allowed(self) -> tuple[int, ...]:
        return (self._last,) if self._last else (1, -1)

    def _check_home(self, now: float) -> None:
        """Accept both directions again once the hand is back where it started."""
        if not self._last:
            return
        away = (self._path.position - self._home)[0] * self._last / self._path.size
        back = away < HOME_RANGE or now - self._swiped_at > HOME_TIME
        if back and self._path.spread(CALM_TIME) < CALM_SPREAD:
            self._last = 0
            self._path.clear()  # so coming back does not count as a swipe

    def _lost(self, now: float) -> int:
        """Catch swipes that start in view and blur out before moving far."""
        if now - self._seen_at > RESET_TIME:
            self.reset()
        if not self.ready or not self._path or self._path.last_time - self._pose_at > POSE_MEMORY:
            return 0
        if self._path.last_time - self._swiped_at < COOLDOWN:
            return 0
        for direction in self._allowed():
            if self._path.vanished(direction, now, VANISH_DISTANCE):
                return self._count(direction, self._path.position, now)
        return 0

    def _count(self, direction: int, origin: np.ndarray, now: float) -> int:
        self._swiped_at = now
        self._last = direction
        self._home = origin
        self._path.clear()  # so the same movement cannot count twice
        return direction
