"""Detect the BMW-style thumb flick: a fist with the thumb out, moved left or right."""

import math
from collections import deque

import numpy as np

from gesture.poses import is_thumb_out, palm_size

THUMB_TIP = 4

# Distances are in palm lengths and times in seconds.
MIN_DISTANCE = 0.6  # how far sideways the thumb must move
MAX_TIME = 0.4  # and how quickly
MAX_SLOPE = 0.9  # up or down movement allowed, compared with sideways
HOME_RANGE = 0.35  # how close to the start counts as having returned
CALM_RANGE = 0.2  # moving less than this for CALM_TIME counts as resting
CALM_TIME = 0.2
NEW_HOME_TIME = 1.5  # resting this long somewhere else makes it the new start
POSE_TIME = 0.4  # judge the pose over this long, since single frames are misread
POSE_SHARE = 0.6
LOST_GRACE = 0.3
MAX_JUMP = 2.5  # a longer move between frames is a tracking mistake


class FlickDetector:
    """Remembers where the thumb rested, so bringing it back is not a second flick."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ready = False  # resting with the thumb out, waiting for a flick
        self._home: np.ndarray | None = None
        self._calm_since: float | None = None
        self._raw: np.ndarray | None = None
        self._position = np.zeros(2)
        self._path: deque[tuple[float, np.ndarray]] = deque()
        self._poses: deque[tuple[float, bool]] = deque()
        self._seen_at = -math.inf

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a flick to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            if now - self._seen_at > LOST_GRACE:
                self.reset()
            return 0
        self._seen_at = now

        self._poses.append((now, is_thumb_out(points)))
        while now - self._poses[0][0] > POSE_TIME:
            self._poses.popleft()
        matches = sum(match for _, match in self._poses)
        in_pose = len(self._poses) >= 5 and matches >= POSE_SHARE * len(self._poses)

        tip = points[THUMB_TIP, :2]
        if self._raw is not None:
            move = (tip - self._raw) / palm_size(points)
            if np.linalg.norm(move) < MAX_JUMP:
                self._position = self._position + move
        self._raw = tip.copy()
        self._path.append((now, self._position))
        while now - self._path[0][0] > MAX_TIME:
            self._path.popleft()

        if not in_pose:
            self.ready = False
            self._home = None
            self._calm_since = None
            return 0

        self._rest(now)
        if self._home is None:
            return 0
        if not self.ready:
            self.ready = np.linalg.norm(self._position - self._home) < HOME_RANGE
            return 0
        return self._flick()

    def _rest(self, now: float) -> None:
        """Update where the thumb rests."""
        recent = np.array([p for time, p in self._path if now - time <= CALM_TIME])
        if np.ptp(recent, axis=0).max() > CALM_RANGE or now - self._path[0][0] < CALM_TIME:
            self._calm_since = None
            return
        if self._calm_since is None:
            self._calm_since = now
        if self._home is None or self.ready or now - self._calm_since > NEW_HOME_TIME:
            self._home = self._position
            self.ready = True

    def _flick(self) -> int:
        across, down = self._position - self._home
        quick = max(abs(self._position[0] - p[0]) for _, p in self._path)
        if min(abs(across), quick) < MIN_DISTANCE or abs(down) > MAX_SLOPE * abs(across):
            return 0
        self.ready = False
        return 1 if across > 0 else -1
