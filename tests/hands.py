"""Simulated hands for tests."""

import math

import numpy as np

from gesture.poses import INDEX, LITTLE, MIDDLE, RING

FPS = 30
PALM = 120  # pixels


def make_hand(tip_offset=(0, 0), straight=(INDEX,), palm=PALM):
    """Build a hand facing the camera with only the given fingers straight."""
    points = np.zeros((21, 3))
    points[1:5] = [(-0.3, -0.2, 0), (-0.4, -0.4, 0), (-0.3, -0.6, 0), (-0.1, -0.7, 0)]
    for finger, x in ((INDEX, -0.3), (MIDDLE, 0), (RING, 0.2), (LITTLE, 0.4)):
        points[finger] = (x, -1, 0)
        points[finger + 1] = (x, -1.4, 0)
        if finger in straight:
            points[finger + 2], points[finger + 3] = (x, -1.7, 0), (x, -1.9, 0)
        else:
            points[finger + 2], points[finger + 3] = (x, -1.2, -0.2), (x, -1.0, -0.1)
    points = points * palm + (640, 400, 0)
    points[:, :2] += np.array(tip_offset) * palm
    return points


def circle(seconds, turns_per_second, radius=0.4):
    for frame in range(int(seconds * FPS)):
        angle = 2 * math.pi * turns_per_second * frame / FPS
        yield radius * math.cos(angle), radius * math.sin(angle)
