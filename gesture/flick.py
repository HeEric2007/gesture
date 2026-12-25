"""Detect the BMW-style thumb flick: a fist moved quickly the way its thumb points."""

import math
from collections import deque

import numpy as np

from gesture.motion import HandPath
from gesture.poses import is_thumb_out, palm_size

THUMB_TIP = 4

SIDE_MEMORY = 0.25  # blur can misplace the thumb just before the hand vanishes
COOLDOWN = 0.55  # seconds
MIN_SIDE = 0.3  # how far to one side the thumb must point, in palm lengths
POSE_FRAMES = 15  # judge the pose over this many, since single frames are misread
POSE_MATCHES = 0.4  # share of those that must match
LATEST_FRAMES = 4  # the newest ones must agree, in case the thumb just turned
RESET_TIME = 1.0  # forget everything if the hand is gone this long


class FlickDetector:
    """Counts movement toward the thumb, so bringing the hand back never counts."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.side = 0  # where the thumb points when ready: 1 right, -1 left
        self._path = HandPath()
        self._poses: deque[tuple[bool, float]] = deque(maxlen=POSE_FRAMES)
        self._last_side = 0
        self._side_at = -math.inf
        self._seen_at = -math.inf
        self._flicked_at = -math.inf

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a flick to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            return self._lost(now)
        self._seen_at = now
        self._path.add(points, now)
        lean = (points[THUMB_TIP, 0] - self._path.position[0]) / palm_size(points)
        self._poses.append((is_thumb_out(points), lean))

        self.side = self._find_side()
        if not self.side:
            return 0
        self._last_side, self._side_at = self.side, now
        if now - self._flicked_at < COOLDOWN or self._path.quick_move(self.side) is None:
            return 0
        return self._count(self.side, now)

    def _find_side(self) -> int:
        """Return the side the thumb points to, or 0 if this is not the pose."""
        leans = [lean for matches, lean in self._poses if matches]
        if len(leans) < max(LATEST_FRAMES, POSE_MATCHES * len(self._poses)):
            return 0
        overall = np.median(leans)
        latest = np.median([lean for _, lean in self._poses][-LATEST_FRAMES:])
        if min(abs(overall), abs(latest)) < MIN_SIDE or overall * latest < 0:
            return 0
        return int(math.copysign(1, overall))

    def _lost(self, now: float) -> int:
        """Catch flicks that start in view and blur out before moving far."""
        if now - self._seen_at > RESET_TIME:
            self.reset()
        if not self._path or self._path.last_time - self._flicked_at < COOLDOWN:
            return 0
        if self._path.last_time - self._side_at > SIDE_MEMORY:
            return 0
        if not self._path.vanished(self._last_side, now):
            return 0
        return self._count(self._last_side, now)

    def _count(self, side: int, now: float) -> int:
        self._flicked_at = now
        self._path.clear()  # so the same movement cannot count twice
        return side
