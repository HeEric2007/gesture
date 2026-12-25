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


def make_peace(angle=25, little=0.0):
    """Index and middle fingers up, this many degrees apart, little finger raised this much."""
    points = make_hand(straight=(INDEX, MIDDLE))
    points[19:21, 1] -= little * PALM
    turn = math.radians(angle)
    turned = np.array([(math.cos(turn), math.sin(turn)), (-math.sin(turn), math.cos(turn))])
    finger = points[MIDDLE : MIDDLE + 4, :2]
    points[MIDDLE : MIDDLE + 4, :2] = finger[0] + (finger - finger[0]) @ turned
    return points


def make_pinch(x=0.0, y=0.0, gap=0.05, others=(MIDDLE, RING, LITTLE)):
    """Thumb and index fingertips this far apart, with the given other fingers up."""
    points = make_hand(straight=others)
    wrist = points[0].copy()
    points[6:9] = wrist + np.array([(-0.4, -1.4, 0), (-0.5, -1.5, 0), (-0.6, -1.35, 0)]) * PALM
    points[4] = points[8] + (-gap * PALM, 0, 0)
    points[:, :2] += np.array((x, y)) * PALM
    return points


def make_snap(is_ready: bool):
    """The hand just before (ready) or after the middle finger slips off the thumb."""
    points = make_hand(straight=(INDEX, MIDDLE) if is_ready else (INDEX,))
    if is_ready:
        points[4] = points[12] + (0.1 * PALM, 0.1 * PALM, 0)
    else:
        points[4] = points[0] + np.array((-0.3, -1.45, 0)) * PALM
    return points


def circle(seconds, turns_per_second, radius=0.4):
    for frame in range(int(seconds * FPS)):
        angle = 2 * math.pi * turns_per_second * frame / FPS
        yield radius * math.cos(angle), radius * math.sin(angle)


def make_thumb(x=0.0, y=0.0, side=1, tucked=False):
    """A fist with the thumb pointing right (1) or left (-1), moved in palms."""
    points = make_hand(straight=())
    wrist = points[0].copy()
    points[1:5] = wrist + np.array(
        [(0.2, -0.35, 0), (0.5, -0.6, 0), (0.9, -0.75, 0), (1.25, -0.8, 0)]
    ) * PALM
    # The fingers are folded, with the knuckles above the wrist.
    for finger, base in ((5, 0.35), (9, 0.1), (13, -0.15), (17, -0.35)):
        points[finger : finger + 4] = wrist + np.array(
            [(base, -1, 0), (base, -1.1, -0.35), (base, -0.8, -0.4), (base, -0.7, -0.2)]
        ) * PALM
    if tucked:
        points[4] = points[6] + (0, 5, 0)
    points[:, 0] = wrist[0] + (points[:, 0] - wrist[0]) * side
    points[:, :2] += np.array((x, y)) * PALM
    return points


def move(start, end, seconds):
    frames = max(1, round(seconds * FPS))
    for frame in range(1, frames + 1):
        share = (1 - math.cos(math.pi * frame / frames)) / 2
        yield tuple(a + (b - a) * share for a, b in zip(start, end))
