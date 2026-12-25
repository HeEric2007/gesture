import numpy as np
import pytest

from gesture.poses import INDEX, LITTLE, MIDDLE, RING, is_two_fingers
from gesture.swipe import SwipeDetector
from hands import FPS, circle, make_hand, make_thumb, move

REST = (0, 0)
LOST = None


def play(positions, straight=(INDEX, MIDDLE), noise=1.5):
    """Return every swipe for a list of (x, y) hand positions."""
    rng = np.random.default_rng(1)
    detector = SwipeDetector()
    swipes = []
    for frame, position in enumerate(positions):
        points = None
        if position is not LOST:
            points = make_hand(position, straight=straight)
            points = points + rng.normal(0, noise, points.shape)
        if result := detector.update(points, frame / FPS):
            swipes.append(result)
    return swipes


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("seconds", [0.1, 0.2, 0.3])
@pytest.mark.parametrize("pause", [0, 0.3, 1.5])
@pytest.mark.parametrize("back", [0.15, 0.3, 0.8])
def test_one_swipe_switches_one_tab(side, seconds, pause, back):
    end = (1.5 * side, 0.3)
    positions = [REST] * 15 + list(move(REST, end, seconds))
    positions += [end] * round(pause * FPS) + list(move(end, REST, back)) + [REST] * 30
    assert play(positions) == [side]


@pytest.mark.parametrize("side", [1, -1])
def test_swiping_in_a_steady_rhythm(side):
    end = (1.8 * side, 0.3)
    positions = [REST] * 15
    for _ in range(6):
        positions += list(move(REST, end, 0.25)) + list(move(end, REST, 0.7))
    assert play(positions) == [side] * 6


@pytest.mark.parametrize("first", [1, -1])
def test_changing_direction(first):
    positions = [REST] * 15
    for side in (first, -first, first):
        end = (1.5 * side, 0.2)
        positions += list(move(REST, end, 0.2)) + list(move(end, REST, 0.5)) + [REST] * 10
    assert play(positions) == [first, -first, first]


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("hidden", [2, 4, 6, 12])
def test_swipes_that_blur_out_of_sight(side, hidden):
    end = (1.6 * side, 0.3)
    out = list(move(REST, end, 0.2))
    positions = [REST] * 15 + out[:2] + [LOST] * hidden + [end] * 3
    positions += list(move(end, REST, 0.7)) + [REST] * 30
    assert play(positions) == [side]


@pytest.mark.parametrize(
    ("end", "seconds"),
    [((1.5, 0), 1.5), ((0.4, 0), 0.2), ((0.1, 1.5), 0.2), ((0.1, -1.5), 0.2)],
    ids=["slow", "small", "down", "up"],
)
def test_other_movements_do_nothing(end, seconds):
    assert play([REST] * 15 + list(move(REST, end, seconds)) + [end] * 10) == []


@pytest.mark.parametrize("straight", [(), (INDEX,), (INDEX, MIDDLE, RING, LITTLE)])
def test_other_poses_do_nothing(straight):
    positions = [REST] * 15 + list(move(REST, (1.5, 0), 0.2)) + [(1.5, 0)] * 10
    assert play(positions, straight=straight) == []


def test_arriving_in_the_pose_does_nothing():
    assert play(list(move((-2, 0), REST, 0.4)) + [REST] * 20) == []


@pytest.mark.parametrize("end", [(0, 1.5), (0.3, 1.5), (-0.5, 1.0)])
def test_lowering_the_hand_out_of_view_does_nothing(end):
    assert play([REST] * 15 + list(move(REST, end, 0.3)) + [LOST] * 45) == []


def test_losing_a_still_hand_does_nothing():
    assert play(([REST] * 20 + [LOST] * 5) * 6 + [LOST] * 45) == []


def test_circles_do_nothing():
    assert play(circle(6, 2.5, 0.5), straight=(INDEX,)) == []


def test_two_finger_pose():
    assert is_two_fingers(make_hand(straight=(INDEX, MIDDLE)))
    assert not is_two_fingers(make_hand())
    assert not is_two_fingers(make_hand(straight=(INDEX, MIDDLE, RING, LITTLE)))
    assert not is_two_fingers(make_thumb())
