import pytest

from gesture.pinch import PinchDetector
from hands import FPS, make_pinch, make_thumb

STILL = [make_pinch()] * 6


def drags(hands):
    pinch = PinchDetector()
    counted = [pinch.update(hand, frame / FPS) for frame, hand in enumerate(hands)]
    return [direction for direction in counted if direction]


def drag(end, gap=0.05, steps=10):
    return [make_pinch(end * step / steps, gap=gap) for step in range(1, steps + 1)]


@pytest.mark.parametrize("direction", [1, -1])
def test_a_drag_counts_once(direction):
    assert drags(STILL + drag(2 * direction)) == [direction]


@pytest.mark.parametrize("direction", [1, -1])
def test_dragging_back_in_the_same_pinch_does_not_count(direction):
    there = drag(direction)
    assert drags(STILL + there + there[::-1] + drag(-direction)) == [direction]


def test_moving_an_open_hand_does_not_count():
    assert drags([make_pinch(gap=0.6)] * 6 + drag(2, gap=0.6) + drag(-2, gap=0.6)) == []


def test_each_new_pinch_counts():
    back = [make_pinch(1 - step / 10, gap=0.6) for step in range(11)]
    assert drags((STILL + drag(1) + back) * 3) == [1, 1, 1]


def test_a_short_or_downward_drag_does_not_count():
    assert drags(STILL + drag(0.4)) == []
    assert drags(STILL + [make_pinch(0.7 * i / 10, 1.5 * i / 10) for i in range(11)]) == []


def test_a_drag_that_blurs_out_of_view_still_counts():
    assert drags(STILL + drag(0.2, steps=2) + [None] * 6 + [make_pinch(1)] * 3) == [1]


def test_a_misread_frame_does_not_end_the_pinch():
    path = STILL + drag(1)
    path[8] = make_pinch(0.2, gap=0.8)
    assert drags(path) == [1]


def test_moving_a_fist_does_not_count():
    assert drags([make_thumb(x / 10, tucked=True) for x in range(20)]) == []


def test_a_pinch_must_be_seen_starting():
    assert drags([make_pinch()] + [None] * 6 + [make_pinch(1)] * 2) == []
