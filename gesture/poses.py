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


def is_pointing(points: np.ndarray, already: bool = False) -> bool:
    """Index finger out, with the middle finger and one more curled.

    Once pointing, a looser match keeps it going, because fingers shift and blur
    while the hand moves.
    """
    index_min, curled_max = (0.0, 0.8) if already else (0.5, 0.6)
    return (
        straightness(points, INDEX) > index_min
        and straightness(points, MIDDLE) < curled_max
        and min(straightness(points, RING), straightness(points, LITTLE)) < curled_max
    )
