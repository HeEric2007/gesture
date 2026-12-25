import pytest

from gesture.poses import INDEX, LITTLE, MIDDLE, RING, straightness
from gesture.snap import SnapDetector
from hands import FPS, PALM, make_hand, make_peace, make_pinch, make_snap, make_thumb

READY, DOWN = make_snap(True), make_snap(False)
OPEN = make_hand(straight=(INDEX, MIDDLE, RING, LITTLE))


def snaps(hands):
    snap = SnapDetector()
    return sum(snap.update(hand, frame / FPS) for frame, hand in enumerate(hands))


def test_a_snap_counts_once():
    assert snaps([READY] * 10 + [DOWN] * 20) == 1


def test_a_blurred_snap_counts():
    assert snaps([READY] * 10 + [None] * 3 + [DOWN] * 20) == 1


def test_repeated_snaps_each_count():
    assert snaps(([READY] * 10 + [DOWN] * 8) * 4) == 4


def test_a_misread_frame_is_not_a_snap():
    assert snaps([DOWN] * 10 + [READY] + [DOWN] * 10) == 0


def test_one_misread_frame_just_before_a_snap_is_ignored():
    assert snaps([READY] * 10 + [OPEN] + [DOWN] * 20) == 1


def test_the_index_finger_may_bend_too():
    down = DOWN.copy()
    down[7] = down[6] + (0.2 * PALM, -0.05 * PALM, 0)
    down[8] = down[7] + (0.15 * PALM, 0, 0)
    assert straightness(down, INDEX) < 0.3
    assert snaps([READY] * 10 + [down] * 20) == 1


def test_scattered_misread_frames_are_not_a_snap():
    assert snaps([READY, DOWN, DOWN] * 10) == 0


def test_a_small_movement_of_the_finger_counts():
    ready = READY.copy()
    ready[12] = DOWN[12] + (READY[12] - DOWN[12]) * 0.75
    ready[4] = ready[12] + (0.5 * PALM, 0, 0)
    assert snaps([ready] * 10 + [DOWN] * 20) == 1


def test_a_thumb_that_stays_on_the_finger_is_not_a_snap():
    resting = DOWN.copy()
    resting[4] = resting[12] + (0.15 * PALM, 0, 0)
    assert snaps(([READY] * 10 + [resting] * 10) * 3) == 0


def test_letting_go_slowly_is_not_a_snap():
    steps = [READY + (DOWN - READY) * step / 20 for step in range(21)]
    assert snaps([READY] * 10 + steps + [DOWN] * 10) == 0


@pytest.mark.parametrize(
    "hand",
    [
        make_hand(),
        make_hand(straight=(INDEX, MIDDLE, RING)),
        make_peace(),
        make_pinch(),
        make_pinch(others=()),
        make_thumb(),
        OPEN,
    ],
)
def test_other_gestures_are_not_snaps(hand):
    fist = make_thumb(tucked=True)
    assert snaps(([hand] * 10 + [fist] * 10) * 2) == 0
