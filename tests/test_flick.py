import math

import numpy as np
import pytest

from gesture.flick import FlickDetector
from gesture.poses import is_thumb_out
from hands import FPS, circle, make_hand, make_thumb

REST = (0, 0)
LOST = None


def move(start, end, seconds):
    frames = max(1, round(seconds * FPS))
    for frame in range(1, frames + 1):
        share = (1 - math.cos(math.pi * frame / frames)) / 2
        yield tuple(a + (b - a) * share for a, b in zip(start, end))


def play(positions, side=1, noise=1.5, glitches=(), **hand):
    """Return every flick for a list of (x, y) hand positions."""
    rng = np.random.default_rng(1)
    detector = FlickDetector()
    flicks = []
    for frame, position in enumerate(positions):
        points = None
        if position is not LOST:
            points = make_thumb(*position, side=side, **hand)
            points = points + rng.normal(0, noise, points.shape)
            if frame in glitches:
                points[4, 0] -= 250 * side
        if result := detector.update(points, frame / FPS):
            flicks.append(result)
    return flicks


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("seconds", [0.1, 0.2, 0.3])
@pytest.mark.parametrize("pause", [0, 0.3, 2.0])
@pytest.mark.parametrize("back", [0.15, 0.3, 0.8])
def test_one_flick_skips_one_song(side, seconds, pause, back):
    end = (1.5 * side, 0.3)
    positions = [REST] * 15 + list(move(REST, end, seconds))
    positions += [end] * round(pause * FPS) + list(move(end, REST, back)) + [REST] * 30
    assert play(positions, side) == [side]


@pytest.mark.parametrize("side", [1, -1])
def test_flicking_in_a_steady_rhythm(side):
    end = (1.8 * side, 0.3)
    positions = [REST] * 15
    for _ in range(6):
        positions += list(move(REST, end, 0.25)) + list(move(end, REST, 0.7))
    assert play(positions, side) == [side] * 6


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("hidden", [2, 4, 6, 12])
def test_flicks_that_blur_out_of_sight(side, hidden):
    """The camera loses the hand mid-flick and finds it on the other side."""
    end = (1.6 * side, 0.3)
    out = list(move(REST, end, 0.2))
    positions = [REST] * 15 + out[:1] + [LOST] * hidden + [end] * 3
    positions += list(move(end, REST, 0.7)) + [REST] * 30
    assert play(positions, side) == [side]


@pytest.mark.parametrize("side", [1, -1])
def test_flicks_that_blur_out_until_the_hand_is_back(side):
    out = list(move(REST, (1.6 * side, 0.3), 0.2))
    positions = [REST] * 15 + out[:3] + [LOST] * 15 + [(0.2 * side, 0)] * 3 + [REST] * 30
    assert play(positions, side) == [side]


@pytest.mark.parametrize("side", [1, -1])
def test_thumb_glitches_do_not_flip_the_direction(side):
    end = (1.8 * side, 0.3)
    positions = [REST] * 15 + list(move(REST, end, 0.25)) + list(move(end, REST, 0.7))
    assert play(positions, side, glitches=(16, 17)) == [side]


def test_right_then_left():
    detector = FlickDetector()
    flicks = []
    frame = 0
    for side in (1, -1):
        end = (1.6 * side, 0.2)
        path = [REST] * 15 + list(move(REST, end, 0.2)) + list(move(end, REST, 0.6))
        for position in path:
            flicks.append(detector.update(make_thumb(*position, side=side), frame / FPS))
            frame += 1
    assert [flick for flick in flicks if flick] == [1, -1]


@pytest.mark.parametrize(
    ("end", "seconds"),
    [((1.5, 0), 1.5), ((0.4, 0), 0.2), ((0.1, 1.5), 0.2), ((0.1, -1.5), 0.2), ((-1.5, 0), 0.2)],
    ids=["slow", "small", "down", "up", "against the thumb"],
)
def test_other_movements_do_nothing(end, seconds):
    assert play([REST] * 15 + list(move(REST, end, seconds)) + [end] * 10) == []


@pytest.mark.parametrize("side", [1, -1])
def test_flicks_that_vanish_almost_at_once(side):
    """A fast flick may show only one blurred frame of movement."""
    positions = [REST] * 15 + [(0.2 * side, -0.15)] + [LOST] * 45 + [REST] * 30
    assert play(positions, side, noise=1.0) == [side]


@pytest.mark.parametrize("end", [(0, 1.5), (0.3, 1.5), (-0.5, 1.0)])
def test_lowering_the_hand_out_of_view_does_nothing(end):
    assert play([REST] * 15 + list(move(REST, end, 0.3)) + [LOST] * 45) == []


def test_losing_a_still_hand_does_nothing():
    assert play(([REST] * 20 + [LOST] * 5) * 6 + [LOST] * 45) == []


def test_a_plain_fist_does_nothing():
    positions = [REST] * 15 + list(move(REST, (1.5, 0), 0.2)) + [(1.5, 0)] * 10
    assert play(positions, tucked=True) == []


def test_putting_the_hand_away_does_nothing():
    assert play([REST] * 30 + [LOST] * 40 + [(3, 0)] * 20) == []


def test_spinning_a_finger_does_nothing():
    detector = FlickDetector()
    assert not any(
        detector.update(make_hand(offset), frame / FPS)
        for frame, offset in enumerate(circle(6, 2.5, 0.7))
    )


def test_thumb_pose():
    assert is_thumb_out(make_thumb())
    assert is_thumb_out(make_thumb(side=-1))
    assert not is_thumb_out(make_thumb(tucked=True))
    assert not is_thumb_out(make_hand())
