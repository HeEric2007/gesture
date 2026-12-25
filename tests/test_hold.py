import pytest

from gesture.hold import HoldDetector
from gesture.poses import INDEX, MIDDLE, RING, is_three_fingers
from hands import FPS, make_hand

THREE = make_hand(straight=(INDEX, MIDDLE, RING))
TWO = make_hand(straight=(INDEX, MIDDLE))


def count(hands, seconds=0.4):
    hold = HoldDetector(is_three_fingers, seconds)
    return sum(hold.update(hand, frame / FPS) for frame, hand in enumerate(hands))


def test_a_long_hold_counts_once():
    assert count([THREE] * 90) == 1


def test_a_short_hold_does_not_count():
    assert count([THREE] * 9 + [TWO] * 30) == 0


def test_misread_frames_do_not_break_a_hold():
    assert count([THREE] * 6 + [TWO, None] + [THREE] * 8) == 1


def test_a_flicker_after_counting_does_not_count_again():
    assert count([THREE] * 20 + [TWO] * 8 + [THREE] * 20) == 1


@pytest.mark.parametrize("between", [TWO, None])
def test_holding_again_counts_again(between):
    assert count([THREE] * 20 + [between] * 20 + [THREE] * 20) == 2


def test_a_moving_hand_does_not_count():
    hands = [make_hand((x / 10, 0), straight=(INDEX, MIDDLE, RING)) for x in range(40)]
    assert count(hands) == 0
