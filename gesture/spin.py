"""Detect the BMW-style gesture of circling a pointed index finger."""

import math
from collections import deque

import numpy as np

from gesture.filters import OneEuroFilter
from gesture.poses import is_pointing, palm_size

INDEX_TIP = 8

# Distances are in palm lengths, angles in degrees, times in seconds.
MIN_STEP = 0.1  # ignore smaller movements as jitter
MAX_TURN = 100  # a sharper turn is a change of direction, not a circle
WINDOW = 2.5
START_TURN = 330  # turning needed within the window before the spin counts
KEEP_TURN = 100  # turning needed within the window to stay active
MIN_CONSISTENCY = 0.9  # how much of the turning must go the same way
IDLE_LIMIT = 0.4
POSE_GRACE = 0.25  # motion blur can hide the hand for a few frames


class SpinDetector:
    """Follows the direction the fingertip travels.

    On a circle that direction keeps turning the same way, so there is no need to
    know the circle's center or size.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.active = False
        self.pointing = False
        self._filter = OneEuroFilter()
        self._raw: np.ndarray | None = None
        self._path = np.zeros(2)
        self._corner = np.zeros(2)
        self._pointing_at = -math.inf
        self._restart_circle()

    def _restart_circle(self) -> None:
        self.active = False
        self._heading: float | None = None
        self._turns: deque[tuple[float, float]] = deque()
        self._moved_at = -math.inf

    @property
    def progress(self) -> float:
        """How close the spin is to starting, from 0 to 1; negative if counterclockwise."""
        net = sum(turn for _, turn in self._turns)
        return max(-1.0, min(1.0, net / START_TURN))

    def update(self, points: np.ndarray | None, now: float) -> float:
        """Return the degrees turned since the last frame; clockwise is positive."""
        if points is None or not is_pointing(points):
            if now - self._pointing_at > POSE_GRACE:
                self.reset()
            return 0.0
        self.pointing = True
        self._pointing_at = now

        # Scale each movement, not the position, so palm jitter adds no movement.
        tip = points[INDEX_TIP, :2]
        if self._raw is not None:
            self._path = self._path + (tip - self._raw) / palm_size(points)
        self._raw = tip.copy()
        position = self._filter(self._path, now)

        step = position - self._corner
        if np.linalg.norm(step) < MIN_STEP:
            if now - self._moved_at > IDLE_LIMIT:
                self._restart_circle()
            return 0.0
        self._corner = position
        self._moved_at = now

        # Image y points down, which makes clockwise positive.
        heading = math.degrees(math.atan2(step[1], step[0]))
        previous, self._heading = self._heading, heading
        if previous is None:
            return 0.0
        turn = (heading - previous + 180) % 360 - 180
        if abs(turn) > MAX_TURN:
            self._restart_circle()
            return 0.0

        self._turns.append((now, turn))
        while now - self._turns[0][0] > WINDOW:
            self._turns.popleft()
        net = abs(sum(t for _, t in self._turns))
        total = sum(abs(t) for _, t in self._turns)

        if self.active:
            if net < KEEP_TURN:
                self._restart_circle()
                return 0.0
            return turn
        self.active = net >= START_TURN and net >= MIN_CONSISTENCY * total
        return 0.0
