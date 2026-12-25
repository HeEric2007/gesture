"""Recognize hand shapes from the 21 joints."""

import numpy as np

INDEX, MIDDLE, RING, LITTLE = 5, 9, 13, 17  # first joint of each finger
THUMB_TIP, INDEX_TIP = 4, 8
PEACE_ANGLES = (16, 60)  # degrees between the fingers; more than this is a misread finger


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
    """Index finger out, with the ring and little fingers curled.

    The middle finger only has to be less straight than the index finger. When the
    hand turns, the camera often sees a curled middle finger as half straight.
    """
    index = straightness(points, INDEX)
    curled = (straightness(points, RING) + straightness(points, LITTLE)) / 2
    return index > 0.4 and curled < 0.5 and straightness(points, MIDDLE) < max(index, 0.8)


def is_thumb_out(points: np.ndarray) -> bool:
    """A fist with the thumb held away from it."""
    fingers = [straightness(points, finger) for finger in (INDEX, MIDDLE, RING, LITTLE)]
    if fingers[0] > 0.5 or sum(fingers) / 4 > 0.3:
        return False
    fist = points[INDEX : INDEX + 4]
    gap = np.linalg.norm(fist - points[4], axis=1).min()
    return bool(gap > 0.35 * palm_size(points))


def is_two_fingers(points: np.ndarray) -> bool:
    """Index and middle fingers out, with the ring and little fingers curled."""
    out = min(straightness(points, INDEX), straightness(points, MIDDLE))
    curled = (straightness(points, RING) + straightness(points, LITTLE)) / 2
    return out > 0.6 and curled < 0.4


def fingertip_reach(points: np.ndarray) -> np.ndarray:
    """How far each fingertip is from the wrist, from index to little finger."""
    tips = points[[INDEX + 3, MIDDLE + 3, RING + 3, LITTLE + 3], :2]
    return np.linalg.norm(tips - points[0, :2], axis=1) / palm_size(points)


def is_three_fingers(points: np.ndarray) -> bool:
    """Index, middle and ring fingers up. The little finger rarely curls fully."""
    up = min(straightness(points, finger) for finger in (INDEX, MIDDLE, RING))
    return up > 0.7 and straightness(points, LITTLE) < 0.7


def is_closed_fist(points: np.ndarray) -> bool:
    """A fist with the thumb tucked against it.

    Curled fingers can look half straight when the fist tips toward the camera, so
    this goes by how close the fingertips are to the palm.
    """
    if fingertip_reach(points).max() > 1.15 or straightness(points, INDEX) > 0.6:
        return False
    fist = points[INDEX : INDEX + 4]
    gap = np.linalg.norm(fist - points[4], axis=1).min()
    return bool(gap < 0.35 * palm_size(points))


def is_opened(points: np.ndarray) -> bool:
    """At least one finger is clearly out of a fist."""
    return bool(fingertip_reach(points).max() > 1.35)


def is_peace_sign(points: np.ndarray) -> bool:
    """Index and middle fingers up and spread apart."""
    index = points[INDEX + 3, :2] - points[INDEX, :2]
    middle = points[MIDDLE + 3, :2] - points[MIDDLE, :2]
    size = np.linalg.norm(index) * np.linalg.norm(middle)
    if not is_two_fingers(points) or not size:
        return False
    angle = np.degrees(np.arccos(np.clip(index @ middle / size, -1, 1)))
    return bool(PEACE_ANGLES[0] < angle < PEACE_ANGLES[1])
