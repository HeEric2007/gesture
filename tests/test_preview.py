import numpy as np
import pytest

from gesture import __main__ as app
from gesture import macos, overlay
from gesture.memory import memory_mb
from gesture.tracking import Hand
from hands import circle, make_hand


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


def test_camera_failure_is_explained():
    class NoCamera:
        def read(self):
            return False, None

    with pytest.raises(RuntimeError, match="Privacy & Security > Camera"):
        app.run(NoCamera(), tracker=None)


def test_spinning_a_finger_raises_the_volume(monkeypatch):
    levels = [0.5]
    monkeypatch.setattr(macos, "get_volume", lambda: levels[-1])
    monkeypatch.setattr(macos, "set_volume", levels.append)
    path = list(circle(3, 1))
    frames = iter(range(len(path)))
    now = {"frame": 0}

    class Camera:
        def read(self):
            now["frame"] = next(frames)
            return True, np.zeros((720, 1280, 3), np.uint8)

    class Tracker:
        def find(self, frame, seconds):
            return Hand(make_hand(path[now["frame"]]), "Right")

    monkeypatch.setattr(app.time, "monotonic", lambda: now["frame"] / 30)
    monkeypatch.setattr(app.cv2, "imshow", lambda name, frame: None)
    monkeypatch.setattr(app.cv2, "getWindowProperty", lambda *args: 1)
    last = len(path) - 1
    monkeypatch.setattr(app.cv2, "waitKey", lambda ms: 27 if now["frame"] == last else -1)

    app.run(Camera(), Tracker())
    assert 0.55 < levels[-1] < 0.65
    assert levels == sorted(levels)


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
