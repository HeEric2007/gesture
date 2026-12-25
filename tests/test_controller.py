import math

import pytest

from gesture import macos
from gesture.controller import Controller
from gesture.poses import INDEX, MIDDLE, RING
from gesture.settings import Settings
from hands import FPS, PALM, circle, make_hand, make_peace, make_pinch, make_snap, make_thumb

FIST = [make_thumb(tucked=True)] * 20
THREE = [make_hand(straight=(INDEX, MIDDLE, RING))] * 20
PEACE = [make_peace()] * 30
OTHER = [make_hand()] * 20
SNAP = [make_snap(True)] * 10 + [make_snap(False)] * 10


@pytest.fixture(autouse=True)
def done(monkeypatch):
    """Record actions instead of doing them on this Mac."""
    actions = []
    for name in ("play_pause", "next_song", "previous_song", "next_tab", "previous_tab", "switch_app", "open_claude"):
        monkeypatch.setattr(macos, name, lambda name=name: actions.append(name))
    monkeypatch.setattr(macos, "get_volume", lambda: 0.5)
    monkeypatch.setattr(macos, "set_volume", lambda level: actions.append(level))
    return actions


def play(hands, settings=Settings()):
    """Show a list of hands, one per frame, and return the messages."""
    controller = Controller(settings)
    messages = [controller.update(hand, frame / FPS) for frame, hand in enumerate(hands)]
    return [message for message in messages if message]


def test_spinning_a_finger_raises_the_volume(monkeypatch):
    levels = [0.5]
    monkeypatch.setattr(macos, "get_volume", lambda: levels[-1])
    monkeypatch.setattr(macos, "set_volume", levels.append)
    play([make_hand(offset) for offset in circle(3, 1)])
    assert 0.57 < levels[-1] < 0.7
    assert levels == sorted(levels)


@pytest.mark.parametrize(("distance", "expected"), [(1, "next"), (-1, "previous")])
def test_flicking_the_thumb_skips_a_song(monkeypatch, distance, expected):
    songs = []
    monkeypatch.setattr(macos, "next_song", lambda: songs.append("next"))
    monkeypatch.setattr(macos, "previous_song", lambda: songs.append("previous"))
    there = [1.5 * distance * step / 6 for step in range(1, 7)]
    path = [0] * 20 + there + there[::-1] + [0] * 20
    play([make_thumb(x, side=distance) for x in path])
    assert songs == [expected]


@pytest.mark.parametrize(("distance", "expected"), [(1, "next"), (-1, "previous")])
def test_pinching_and_dragging_switches_tabs(monkeypatch, distance, expected):
    tabs = []
    monkeypatch.setattr(macos, "next_tab", lambda: tabs.append("next"))
    monkeypatch.setattr(macos, "previous_tab", lambda: tabs.append("previous"))
    there = [distance * step / 10 for step in range(11)]
    drag = [make_pinch(x) for x in [0] * 6 + there]
    back = [make_pinch(x, gap=0.6) for x in there[::-1] + [0] * 10]
    play((drag + back) * 2)
    assert tabs == [expected] * 2


def test_holding_three_fingers_opens_claude(monkeypatch):
    opened = []
    monkeypatch.setattr(macos, "open_claude", lambda: opened.append(True))
    play([make_hand(straight=(INDEX, MIDDLE, RING))] * 40)
    assert opened == [True]


@pytest.mark.parametrize(("tucked", "expected"), [(True, [True]), (False, [])])
def test_holding_a_fist_plays_or_pauses(monkeypatch, tucked, expected):
    pressed = []
    monkeypatch.setattr(macos, "play_pause", lambda: pressed.append(True))
    play([make_thumb(tucked=tucked)] * 40)
    assert pressed == expected


def test_a_peace_sign_pauses_and_resumes(monkeypatch):
    pressed = []
    monkeypatch.setattr(macos, "play_pause", lambda: pressed.append(True))
    fist, peace, other = [make_thumb(tucked=True)] * 20, [make_peace()] * 30, [make_hand()] * 20
    play(peace + other + fist)
    assert pressed == []
    play(peace + other + fist + other + peace + other + fist)
    assert pressed == [True]


@pytest.mark.parametrize(("angle", "little"), [(15, 0), (25, 0.2), (40, 0)])
def test_a_relaxed_peace_sign_pauses(monkeypatch, angle, little):
    pressed = []
    monkeypatch.setattr(macos, "play_pause", lambda: pressed.append(True))
    play([make_peace(angle, little)] * 25 + [make_thumb(tucked=True)] * 20)
    assert pressed == []


@pytest.mark.parametrize("angle", [0, 10, 90])
def test_two_fingers_together_do_not_pause(monkeypatch, angle):
    pressed = []
    monkeypatch.setattr(macos, "play_pause", lambda: pressed.append(True))
    play([make_peace(angle)] * 40 + [make_thumb(tucked=True)] * 20)
    assert pressed == [True]


def test_a_closed_hand_that_keeps_moving_does_nothing(done):
    fist = make_thumb(tucked=True)
    shifts = [0.2 * PALM * math.sin(2 * math.pi * 3 * frame / 30) for frame in range(90)]
    assert play([fist + (0, shift, 0) for shift in shifts]) == []
    assert play([fist + (0, shift / 10, 0) for shift in shifts]) == ["Play/pause"]


def test_snapping_switches_apps_and_nothing_else(done):
    assert play(SNAP + FIST[:10] + SNAP) == ["Switch app"] * 2
    assert done == ["switch_app"] * 2


@pytest.mark.parametrize("misread", [3, 2])
def test_a_relaxed_pointing_hand_still_changes_the_volume(done, misread):
    """The thumb rests on the middle finger, which is often seen as being out."""
    hands = []
    for frame, offset in enumerate(circle(4, 2)):
        hand = make_hand(offset)
        if frame % misread == 0:
            hand[11], hand[12] = hand[9] - (0, 0.55 * PALM, 0), hand[9] - (0, 0.45 * PALM, 0)
        hand[4] = hand[12] + (-0.15 * PALM, 0, 0)
        hands.append(hand)
    messages = play(hands)
    assert len(messages) > 80 and all(message.startswith("Volume") for message in messages)


@pytest.mark.parametrize("speed", [1, 2, 3])
def test_a_thumb_near_the_circling_finger_still_changes_the_volume(done, speed):
    """It looks like a pinch, but a clear circle wins."""
    hands = [make_hand(offset) for offset in circle(5, speed)]
    for hand in hands:
        hand[4] = hand[8] + (-0.05 * PALM, 0.2 * PALM, 0)
    messages = play(hands)
    assert sum(message.startswith("Volume") for message in messages) > 60


def test_dragging_back_and_forth_does_not_change_the_volume(done):
    there = [make_pinch(x / 5) for x in range(11)]
    back = [make_pinch(x / 5, 0.6 * math.sin(math.pi * x / 10), gap=0.6) for x in range(10, -1, -1)]
    assert play(([make_pinch()] * 6 + there + back) * 4) == ["Next tab"] * 4


def test_other_gestures_work_soon_after_a_snap(done):
    play(SNAP + OTHER + FIST)
    assert done == ["switch_app", "play_pause"]


def test_gestures_can_be_given_other_actions(done):
    play(FIST + OTHER + THREE, Settings(fist="next_tab", three="play_pause"))
    assert done == ["next_tab", "play_pause"]


def test_sideways_gestures_can_be_swapped(done):
    drag = [make_pinch(x / 10) for x in [0] * 6 + list(range(11))]
    play(drag, Settings(pinch="songs"))
    assert done == ["next_song"]


@pytest.mark.parametrize(
    ("name", "hands"),
    [
        ("spin", [make_hand(offset) for offset in circle(3, 1)]),
        ("flick", [make_thumb(x / 4) for x in [0] * 20 + list(range(7))]),
        ("pinch", [make_pinch(x / 10) for x in [0] * 6 + list(range(11))]),
        ("three", THREE),
        ("fist", FIST),
        ("peace", PEACE),
        ("snap", SNAP),
    ],
)
def test_each_gesture_can_be_turned_off(done, name, hands):
    assert play(hands)
    done.clear()
    assert play(hands, Settings(**{name: "none"})) == []
    assert done == []


def test_volume_speed_and_hold_time_follow_the_settings(done):
    spin = [make_hand(offset) for offset in circle(3, 1)]
    play(spin, Settings(volume_per_circle=0.04))
    slow = done[-1] - 0.5
    play(spin, Settings(volume_per_circle=0.12))
    assert done[-1] - 0.5 == pytest.approx(3 * slow)
    done.clear()
    play(FIST, Settings(hold_seconds=1.0))
    assert done == []


def test_settings_can_change_while_running(done):
    controller = Controller()
    controller.apply(Settings(fist="open_claude"))
    for frame, hand in enumerate(FIST):
        controller.update(hand, frame / FPS)
    assert done == ["open_claude"]


def test_a_refused_action_is_explained(monkeypatch):
    def refuse():
        raise macos.ActionError("Accessibility permission is needed to send keys.")

    monkeypatch.setattr(macos, "play_pause", refuse)
    assert play(FIST) == ["Accessibility permission is needed to send keys."]
