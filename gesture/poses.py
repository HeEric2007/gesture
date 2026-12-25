"""Recognize hand shapes from the 21 joints."""

import numpy as np

INDEX, MIDDLE, RING, LITTLE = 5, 9, 13, 17  # first joint of each finger


def palm_size(points: np.ndarray) -> float:
    """Palm length in pixels, used so gestures work at any distance."""
    length = np.linalg.norm(points[MIDDLE] - points[0])
    width = np.linalg.norm(points[INDEX] - points[LITTLE])
    return float(max(length, width, 1.0))


def straightness(points: np.ndarray, finger: int) -> float:
    """Return 1 for a straight finger, 0 for a right-angle bend, less when curled."""
    base = points[finger + 1] - points[finger]
    end = points[finger + 3] - points[finger + 1]
    size = np.linalg.norm(base) * np.linalg.norm(end)
    return float(base @ end / size) if size else 0.0


def is_pointing(points: np.ndarray) -> bool:
    """Index finger out, with the middle finger and one more curled."""
    return (
        straightness(points, INDEX) > 0.6
        and straightness(points, MIDDLE) < 0.5
        and min(straightness(points, RING), straightness(points, LITTLE)) < 0.5
    )
