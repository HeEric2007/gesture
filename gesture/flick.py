"""Detect the BMW-style thumb flick: a fist moved quickly the way its thumb points."""

import math
from collections import deque

import numpy as np

from gesture.poses import is_thumb_out, palm_size

THUMB_TIP = 4

# Distances are in palm lengths and times in seconds.
MIN_DISTANCE = 0.75  # how far the hand must move
MAX_TIME = 0.27  # and how quickly
MAX_SLOPE = 1.5  # up or down movement allowed, compared with sideways
MAX_GAP = 0.6  # a fast flick can blur the hand out of sight for this long
LOST_TIME = 0.08  # if the hand vanishes for this long, judge by its last movement
LOST_DISTANCE = 0.1  # how far it must have moved in its last LOST_WINDOW
LOST_WINDOW = 0.1
SIDE_MEMORY = 0.25  # blur can misplace the thumb just before the hand vanishes
COOLDOWN = 0.55
MIN_SIDE = 0.3  # how far to one side the thumb must point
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
        self._path: deque[tuple[float, np.ndarray]] = deque()
        self._poses: deque[tuple[bool, float]] = deque(maxlen=POSE_FRAMES)
        self._flicked_at = -math.inf
        self._last_side = 0
        self._seen_at = -math.inf
        self._side_at = -math.inf

    def update(self, points: np.ndarray | None, now: float) -> int:
        """Return 1 for a flick to the right, -1 for one to the left, otherwise 0."""
        if points is None:
            return self._lost(now)
        self._seen_at = now

        size = palm_size(points)
        # The middle of all joints stays steady when a single one is misplaced.
        center = np.median(points[:, :2], axis=0)
        lean = (points[THUMB_TIP, 0] - center[0]) / size
        self._poses.append((is_thumb_out(points), lean))
        self._path.append((now, center, size))
        while now - self._path[0][0] > MAX_TIME + MAX_GAP:
            self._path.popleft()

        self.side = self._find_side()
        if self.side:
            self._last_side, self._side_at = self.side, now
        return self._flick(now) if self.side else 0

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

    def _moved(self, start: int) -> bool:
        """Whether the hand moved toward the thumb since the given point of the path."""
        size = float(np.median([size for _, _, size in self._path]))
        across, down = (self._path[-1][1] - self._path[start][1]) / size
        return across * self.side >= MIN_DISTANCE and abs(down) <= MAX_SLOPE * abs(across)

    def _flick(self, now: float) -> int:
        if now - self._flicked_at < COOLDOWN:
            return 0
        for start in range(len(self._path) - 2, -1, -1):
            # Time without the hand does not count, since a flick can hide it.
            times = [time for time, _, _ in list(self._path)[start:]]
            gap = max(np.diff(times))
            hidden = gap if gap > LOST_TIME else 0
            if times[-1] - times[0] - hidden > MAX_TIME:
                return 0
            if self._moved(start):
                return self._count(self.side, now)
        return 0

    def _lost(self, now: float) -> int:
        """Catch flicks that start in view and blur out before moving far."""
        if now - self._seen_at > RESET_TIME:
            self.reset()
        if not self._path:
            return 0
        last, center, _ = self._path[-1]
        if now - last < LOST_TIME or last - self._flicked_at < COOLDOWN:
            return 0
        if last - self._side_at > SIDE_MEMORY:
            return 0
        size = float(np.median([size for _, _, size in self._path]))
        moves = [(center - c) / size for time, c, _ in self._path if last - time <= LOST_WINDOW]
        across, down = max(moves, key=lambda move: move[0] * self._last_side)
        if across * self._last_side < LOST_DISTANCE or abs(down) > MAX_SLOPE * abs(across):
            return 0
        return self._count(self._last_side, now)

    def _count(self, side: int, now: float) -> int:
        self._flicked_at = now
        self._path.clear()  # so the same movement cannot count twice
        return side
