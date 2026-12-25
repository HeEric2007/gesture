"""Follow the whole hand to find quick sideways movements."""

from collections import deque

import numpy as np

from gesture.poses import palm_size

# Distances are in palm lengths and times in seconds.
MIN_DISTANCE = 0.75  # how far the hand must move
MAX_TIME = 0.27  # and how quickly
MAX_SLOPE = 1.5  # up or down movement allowed, compared with sideways
MAX_GAP = 0.6  # a fast movement can blur the hand out of sight for this long
LOST_TIME = 0.08  # if the hand vanishes for this long, judge by its last movement
LOST_DISTANCE = 0.1  # how far it must have moved in its last LOST_WINDOW
LOST_WINDOW = 0.1


class HandPath:
    """The recent path of the hand. Directions are 1 for right and -1 for left."""

    def __init__(self) -> None:
        self._points: deque[tuple[float, np.ndarray, float]] = deque()

    def __bool__(self) -> bool:
        return bool(self._points)

    @property
    def last_time(self) -> float:
        return self._points[-1][0]

    @property
    def position(self) -> np.ndarray:
        return self._points[-1][1]

    @property
    def size(self) -> float:
        return float(np.median([size for _, _, size in self._points]))

    def add(self, points: np.ndarray, now: float) -> None:
        # The middle of all joints stays steady when a single one is misplaced.
        self._points.append((now, np.median(points[:, :2], axis=0), palm_size(points)))
        while now - self._points[0][0] > MAX_TIME + MAX_GAP:
            self._points.popleft()

    def clear(self) -> None:
        self._points.clear()

    def quick_move(self, direction: int) -> np.ndarray | None:
        """Return where a quick movement in the direction started, if there was one."""
        points = list(self._points)
        for start in range(len(points) - 2, -1, -1):
            # Time without the hand does not count, since the movement can hide it.
            times = [time for time, _, _ in points[start:]]
            gap = max(np.diff(times))
            hidden = gap if gap > LOST_TIME else 0
            if times[-1] - times[0] - hidden > MAX_TIME:
                return None
            origin = points[start][1]
            if self._is_sideways(self.position - origin, direction, MIN_DISTANCE):
                return origin
        return None

    def vanished(self, direction: int, now: float, distance: float = LOST_DISTANCE) -> bool:
        """Whether the hand disappeared just as it started moving in the direction."""
        if not self or now - self.last_time < LOST_TIME:
            return False
        moves = [
            self.position - position
            for time, position, _ in self._points
            if self.last_time - time <= LOST_WINDOW
        ]
        furthest = max(moves, key=lambda move: move[0] * direction)
        return self._is_sideways(furthest, direction, distance)

    def spread(self, seconds: float) -> float:
        """Return how far the hand moved around lately, or infinity if not seen that long."""
        recent = [p for time, p, _ in self._points if self.last_time - time <= seconds]
        if not recent or self.last_time - self._points[0][0] < seconds:
            return float("inf")
        return float(np.ptp(recent, axis=0).max()) / self.size

    def _is_sideways(self, move: np.ndarray, direction: int, distance: float) -> bool:
        across, down = move / self.size
        return across * direction >= distance and abs(down) <= MAX_SLOPE * abs(across)
