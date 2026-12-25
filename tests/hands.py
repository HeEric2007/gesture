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


def make_thumb(x=0.0, y=0.0, tilt=0.0, tucked=False):
    """A fist with the thumb pointing up, moved in palms and tilted in degrees."""
    points = make_hand(straight=())
    wrist = points[0].copy()
    points[1:5] = wrist + np.array(
        [(0.2, -0.35, 0), (0.4, -0.65, 0), (0.45, -1.0, 0), (0.45, -1.3, 0)]
    ) * PALM
    # A fist seen from the side: knuckles far from the wrist, fingertips folded back.
    for finger, height in ((5, -0.6), (9, -0.4), (13, -0.2), (17, 0.0)):
        points[finger : finger + 4] = wrist + np.array(
            [(0.92, height, 0), (1.0, height, -0.35), (0.7, height, -0.4), (0.6, height, -0.2)]
        ) * PALM
    if tucked:
        points[4] = points[6] + (0, -5, 0)
    angle = math.radians(tilt)
    turn = np.array([(math.cos(angle), -math.sin(angle)), (math.sin(angle), math.cos(angle))])
    points[:, :2] = (points[:, :2] - wrist[:2]) @ turn.T + wrist[:2] + np.array((x, y)) * PALM
    return points
