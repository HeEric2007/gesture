import math

import numpy as np
import pytest

from gesture.flick import FlickDetector
from gesture.poses import is_thumb_out
from hands import FPS, circle, make_hand, make_thumb


def move(start, end, seconds):
    frames = max(1, round(seconds * FPS))
    for frame in range(1, frames + 1):
        share = (1 - math.cos(math.pi * frame / frames)) / 2
        yield tuple(a + (b - a) * share for a, b in zip(start, end))


def play(poses, noise=1.0, **hand):
    """Return every flick for a list of (x, y, tilt) hand positions."""
    rng = np.random.default_rng(1)
    detector = FlickDetector()
    flicks = []
    for frame, pose in enumerate(poses):
        points = None if pose is None else make_thumb(*pose, **hand)
        if points is not None:
            points = points + rng.normal(0, noise, points.shape)
        if result := detector.update(points, frame / FPS):
            flicks.append(result)
    return flicks


REST = (0, 0, 0)


@pytest.mark.parametrize("direction", [1, -1])
@pytest.mark.parametrize("seconds", [0.1, 0.2, 0.3])
@pytest.mark.parametrize("pause", [0, 0.3, 1.0])
@pytest.mark.parametrize("out", [(1.0, 0.1, 0), (0.2, 0, 50), (0.5, 0, 30)])
def test_one_flick_skips_one_song(direction, seconds, pause, out):
    end = (out[0] * direction, out[1], out[2] * direction)
    poses = [REST] * 20 + list(move(REST, end, seconds))
    poses += [end] * round(pause * FPS) + list(move(end, REST, seconds)) + [REST] * 30
    assert play(poses) == [direction]


def test_repeated_flicks_each_count():
    poses = [REST] * 20
    for _ in range(4):
        end = (0.9, 0, 0)
        poses += list(move(REST, end, 0.2)) + list(move(end, REST, 0.2)) + [REST] * 4
    assert play(poses) == [1, 1, 1, 1]


def test_right_then_left():
    poses = [REST] * 20
    for end in ((0.9, 0, 0), (-0.9, 0, 0)):
        poses += list(move(REST, end, 0.2)) + list(move(end, REST, 0.2)) + [REST] * 8
    assert play(poses) == [1, -1]


def test_a_flick_survives_a_lost_frame():
    out = list(move(REST, (1.0, 0, 0), 0.2))
    out[2] = None
    assert play([REST] * 20 + out + [(1.0, 0, 0)] * 5) == [1]


@pytest.mark.parametrize(
    ("end", "seconds"),
    [((1.5, 0, 0), 2.0), ((0.3, 0, 0), 0.2), ((0.1, 1.2, 0), 0.2), ((0.1, -1.2, 0), 0.2)],
    ids=["slow", "small", "down", "up"],
)
def test_other_movements_do_nothing(end, seconds):
    poses = [REST] * 20 + list(move(REST, end, seconds)) + [end] * 10
    assert play(poses) == []


def test_a_plain_fist_does_nothing():
    poses = [REST] * 20 + list(move(REST, (1.0, 0, 0), 0.2)) + [(1.0, 0, 0)] * 10
    assert play(poses, tucked=True) == []


def test_arriving_in_the_pose_does_nothing():
    assert play(list(move((-2, 0, 0), REST, 0.4)) + [REST] * 20) == []


def test_spinning_a_finger_does_nothing():
    detector = FlickDetector()
    assert not any(
        detector.update(make_hand(offset), frame / FPS)
        for frame, offset in enumerate(circle(6, 2.5, 0.7))
    )


def test_thumb_pose():
    assert is_thumb_out(make_thumb())
    assert not is_thumb_out(make_thumb(tucked=True))
    assert not is_thumb_out(make_hand())
