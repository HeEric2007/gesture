import math

import numpy as np
import pytest

from gesture.filters import OneEuroFilter
from gesture.poses import INDEX, LITTLE, MIDDLE, RING, is_pointing
from gesture.spin import SpinDetector
from hands import FPS, circle, make_hand

def total_turn(path, noise=0.0, **hand):
    rng = np.random.default_rng(1)
    spin = SpinDetector()
    total = 0.0
    for frame, offset in enumerate(path):
        points = None if offset is None else make_hand(offset, **hand)
        if points is not None:
            points += rng.normal(0, noise, points.shape)
        total += spin.update(points, frame / FPS)
    return total


@pytest.mark.parametrize("speed", [0.4, 0.6, 1.0, 2.0])
@pytest.mark.parametrize("radius", [0.25, 0.5, 1.0])
@pytest.mark.parametrize("direction", [1, -1])
def test_circles_count_in_the_right_direction(speed, radius, direction):
    total = total_turn(circle(6, speed * direction, radius), noise=1.0)
    turned = 360 * 6 * speed * direction
    # Up to about one circle is spent starting the gesture.
    assert 0.5 < total / turned <= 1.0


@pytest.mark.parametrize("palm", [60, 250])
def test_works_near_and_far(palm):
    assert total_turn(circle(3, 1), noise=palm / 120, palm=palm) > 500


def test_brief_tracking_loss_does_not_stop_the_spin():
    path = list(circle(4, 1))
    path[60:64] = [None] * 4
    assert total_turn(path) > 800


def test_repeated_short_losses_do_not_stop_the_spin():
    path = list(circle(6, 1))
    for start in range(10, 170, 20):
        path[start : start + 5] = [None] * 5
    assert total_turn(path, noise=1.5) > 0.5 * 360 * 6


def test_misread_fingers_do_not_stop_the_spin():
    spin = SpinDetector()
    total = 0.0
    for frame, offset in enumerate(circle(6, 1)):
        misread = frame % 20 < 6
        straight = (INDEX, MIDDLE) if misread else (INDEX,)
        total += spin.update(make_hand(offset, straight=straight), frame / FPS)
    assert total > 0.5 * 360 * 6


def test_a_fingertip_glitch_does_not_stop_the_spin():
    path = list(circle(6, 1))
    for frame in range(15, 180, 30):
        path[frame] = (path[frame][0] + 0.5, path[frame][1] - 0.4)
    assert total_turn(path, noise=1.0) > 0.6 * 360 * 6


def test_less_than_half_a_circle_does_nothing():
    assert total_turn(circle(0.5, 1)) == 0


def test_holding_still_does_nothing():
    assert total_turn([(0, 0)] * 300, noise=2.0) == 0


@pytest.mark.parametrize("speed", [0.5, 1, 2])
@pytest.mark.parametrize("axis", [(1, 0), (0, 1), (0.7, 0.7)])
def test_waving_back_and_forth_does_nothing(speed, axis):
    wave = (math.sin(2 * math.pi * speed * f / FPS) for f in range(300))
    assert total_turn([(axis[0] * w, axis[1] * w) for w in wave], noise=1.5) == 0


def test_circling_an_open_hand_does_nothing():
    open_hand = (INDEX, MIDDLE, RING, LITTLE)
    assert total_turn(circle(4, 1), straight=open_hand) == 0


def test_stopping_ends_the_spin():
    spin = SpinDetector()
    path = list(circle(3, 1))
    for frame, offset in enumerate(path):
        spin.update(make_hand(offset), frame / FPS)
    assert spin.active
    for frame in range(len(path), len(path) + 30):
        spin.update(make_hand(path[-1]), frame / FPS)
    assert not spin.active


def test_pointing_needs_only_the_index_finger():
    assert is_pointing(make_hand())
    assert not is_pointing(make_hand(straight=()))
    assert not is_pointing(make_hand(straight=(INDEX, MIDDLE)))


def test_filter_steadies_a_still_hand():
    rng = np.random.default_rng(1)
    noisy = rng.normal(0, 0.02, (300, 2))
    smooth = OneEuroFilter()
    out = np.array([smooth(value, i / FPS) for i, value in enumerate(noisy)])
    assert out[30:].std() < 0.7 * noisy[30:].std()


@pytest.mark.parametrize("direction", [1, -1])
def test_progress_fills_before_the_spin_starts(direction):
    spin = SpinDetector()
    seen = []
    for frame, offset in enumerate(circle(3, direction)):
        spin.update(make_hand(offset), frame / FPS)
        assert spin.pointing
        if not spin.active:
            seen.append(spin.progress * direction)
    assert spin.active
    assert seen[0] == 0
    assert any(0.4 < value < 0.6 for value in seen)
    assert min(seen) >= 0
    assert seen[-1] > 0.85


def test_opening_the_hand_clears_the_ring():
    spin = SpinDetector()
    for frame, offset in enumerate(circle(1, 1)):
        spin.update(make_hand(offset), frame / FPS)
    for frame in range(30, 60):
        spin.update(make_hand(straight=(INDEX, MIDDLE, RING, LITTLE)), frame / FPS)
    assert not spin.pointing
    assert spin.progress == 0
