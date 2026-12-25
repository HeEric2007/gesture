import numpy as np
import pytest

from gesture import __main__ as app
from gesture import macos, overlay
from gesture.memory import memory_mb
from gesture.poses import INDEX, MIDDLE, RING
from gesture.tracking import Hand
from hands import circle, make_hand, make_peace, make_pinch, make_thumb


def test_rate_counter_settles_on_the_frame_rate():
    rate = app.RateCounter()
    assert rate.tick(0) == 0
    for frame in range(1, 100):
        rate.tick(frame / 30)
    assert rate.fps == pytest.approx(30)


def test_drawing_survives_a_hand_partly_off_screen():
    frame = np.zeros((100, 100, 3), np.uint8)
    points = np.linspace((-50, -50, 0), (150, 150, 0), 21)
    overlay.draw_hand(frame, Hand(points, "Left"))
    overlay.draw_status(frame, "30 FPS")
    assert frame.any()


def test_camera_failure_is_explained(monkeypatch):
    class NoCamera:
        def read(self):
            return False, None

    clock = iter(range(1000))
    monkeypatch.setattr(app.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(app.time, "sleep", lambda seconds: None)
    with pytest.raises(RuntimeError, match="Privacy & Security > Camera"):
        app.run(NoCamera(), tracker=None)


def test_missed_pictures_do_not_stop_the_app(monkeypatch):
    shown = []

    class Camera:
        reads = 0

        def read(self):
            self.reads += 1
            missed = 3 <= self.reads <= 8
            return not missed, None if missed else np.zeros((720, 1280, 3), np.uint8)

    class Tracker:
        def find(self, frame, seconds):
            return None

    monkeypatch.setattr(app.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(app.cv2, "imshow", lambda name, frame: shown.append(frame))
    monkeypatch.setattr(app.cv2, "getWindowProperty", lambda *args: 1)
    monkeypatch.setattr(app.cv2, "waitKey", lambda ms: 27 if len(shown) == 10 else -1)
    app.run(Camera(), Tracker())
    assert len(shown) == 10


def play(monkeypatch, hands):
    """Run the app on a list of hands, one per frame."""
    now = {"frame": -1}

    class Camera:
        def read(self):
            now["frame"] += 1
            return True, np.zeros((720, 1280, 3), np.uint8)

    class Tracker:
        def find(self, frame, seconds):
            return Hand(hands[now["frame"]], "Right")

    monkeypatch.setattr(app.time, "monotonic", lambda: now["frame"] / 30)
    monkeypatch.setattr(app.cv2, "imshow", lambda name, frame: None)
    monkeypatch.setattr(app.cv2, "getWindowProperty", lambda *args: 1)
    last = len(hands) - 1
    monkeypatch.setattr(app.cv2, "waitKey", lambda ms: 27 if now["frame"] == last else -1)
    app.run(Camera(), Tracker())


def test_spinning_a_finger_raises_the_volume(monkeypatch):
    levels = [0.5]
    monkeypatch.setattr(macos, "get_volume", lambda: levels[-1])
    monkeypatch.setattr(macos, "set_volume", levels.append)
    play(monkeypatch, [make_hand(offset) for offset in circle(3, 1)])
    assert 0.57 < levels[-1] < 0.7
    assert levels == sorted(levels)


@pytest.mark.parametrize(("distance", "expected"), [(1, "next"), (-1, "previous")])
def test_flicking_the_thumb_skips_a_song(monkeypatch, distance, expected):
    songs = []
    monkeypatch.setattr(app, "next_song", lambda: songs.append("next"))
    monkeypatch.setattr(app, "previous_song", lambda: songs.append("previous"))
    there = [1.5 * distance * step / 6 for step in range(1, 7)]
    path = [0] * 20 + there + there[::-1] + [0] * 20
    play(monkeypatch, [make_thumb(x, side=distance) for x in path])
    assert songs == [expected]


@pytest.mark.parametrize(("distance", "expected"), [(1, "next"), (-1, "previous")])
def test_pinching_and_dragging_switches_tabs(monkeypatch, distance, expected):
    tabs = []
    monkeypatch.setattr(app, "next_tab", lambda: tabs.append("next"))
    monkeypatch.setattr(app, "previous_tab", lambda: tabs.append("previous"))
    there = [distance * step / 10 for step in range(11)]
    drag = [make_pinch(x) for x in [0] * 6 + there]
    back = [make_pinch(x, gap=0.6) for x in there[::-1] + [0] * 10]
    play(monkeypatch, (drag + back) * 2)
    assert tabs == [expected] * 2


def test_holding_three_fingers_opens_claude(monkeypatch):
    opened = []
    monkeypatch.setattr(app, "open_claude", lambda: opened.append(True))
    play(monkeypatch, [make_hand(straight=(INDEX, MIDDLE, RING))] * 40)
    assert opened == [True]


@pytest.mark.parametrize(("tucked", "expected"), [(True, [True]), (False, [])])
def test_holding_a_fist_plays_or_pauses(monkeypatch, tucked, expected):
    pressed = []
    monkeypatch.setattr(app, "play_pause", lambda: pressed.append(True))
    play(monkeypatch, [make_thumb(tucked=tucked)] * 40)
    assert pressed == expected


def test_a_peace_sign_pauses_and_resumes(monkeypatch):
    pressed = []
    monkeypatch.setattr(app, "play_pause", lambda: pressed.append(True))
    fist, peace, other = [make_thumb(tucked=True)] * 20, [make_peace()] * 30, [make_hand()] * 20
    play(monkeypatch, peace + other + fist)
    assert pressed == []
    play(monkeypatch, peace + other + fist + other + peace + other + fist)
    assert pressed == [True]


@pytest.mark.parametrize(("angle", "little"), [(15, 0), (25, 0.2), (40, 0)])
def test_a_relaxed_peace_sign_pauses(monkeypatch, angle, little):
    pressed = []
    monkeypatch.setattr(app, "play_pause", lambda: pressed.append(True))
    play(monkeypatch, [make_peace(angle, little)] * 25 + [make_thumb(tucked=True)] * 20)
    assert pressed == []


@pytest.mark.parametrize("angle", [0, 10, 90])
def test_two_fingers_together_do_not_pause(monkeypatch, angle):
    pressed = []
    monkeypatch.setattr(app, "play_pause", lambda: pressed.append(True))
    play(monkeypatch, [make_peace(angle)] * 40 + [make_thumb(tucked=True)] * 20)
    assert pressed == [True]


def test_stops_when_using_too_much_memory(monkeypatch):
    class Camera:
        def read(self):
            return True, np.zeros((720, 1280, 3), np.uint8)

    class Tracker:
        def find(self, frame, seconds):
            return None

    monkeypatch.setattr(app, "memory_mb", lambda: app.MEMORY_LIMIT_MB + 1)
    with pytest.raises(RuntimeError, match="too much memory"):
        app.run(Camera(), Tracker())


def test_memory_reading_follows_real_use():
    before = memory_mb()
    block = np.ones(50_000_000, np.uint8)
    assert 40 < memory_mb() - before < 60
    del block
