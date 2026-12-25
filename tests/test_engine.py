import threading
import time

import numpy as np
import pytest

from gesture import engine as engine_module
from gesture import macos, overlay
from gesture.engine import Engine, RateCounter
from gesture.memory import memory_mb
from gesture.recording import Recorder
from gesture.settings import Settings
from gesture.tracking import Hand
from hands import make_peace, make_thumb


class Camera:
    """Gives black pictures, or none at all while `works` is off."""

    def __init__(self):
        self.works, self.released = True, False

    def read(self):
        time.sleep(0.002)
        return self.works, np.zeros((720, 1280, 3), np.uint8) if self.works else None

    def release(self):
        self.released = True


class Tracker:
    hand = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def find(self, frame, seconds):
        return None if Tracker.hand is None else Hand(Tracker.hand, "Right")


@pytest.fixture
def camera(monkeypatch):
    camera = Camera()
    Tracker.hand = None
    monkeypatch.setattr(engine_module, "camera_permission", lambda: 3)
    monkeypatch.setattr(engine_module, "open_camera", lambda number: camera)
    monkeypatch.setattr(engine_module, "HandTracker", Tracker)
    return camera


@pytest.fixture
def engine(camera):
    engine = Engine(Settings(hold_seconds=0.2))
    yield engine
    engine.stop()


def wait_for(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "took too long"
        time.sleep(0.005)


def test_turning_on_and_off(engine, camera):
    assert not engine.is_on
    engine.start()
    wait_for(lambda: engine.watching)
    assert engine.is_on and not camera.released
    engine.stop()
    assert not engine.is_on and camera.released and not engine.watching
    engine.start()
    wait_for(lambda: engine.watching)


def test_turning_off_does_not_block_the_interface(engine, camera):
    engine.start()
    wait_for(lambda: engine.watching)
    engine.stop(wait=False)
    assert not engine.is_on
    engine.start()  # at once, while the camera is still closing
    assert engine.is_on


def test_starting_twice_uses_one_camera(engine):
    engine.start()
    before = threading.active_count()
    engine.start()
    assert threading.active_count() == before


def test_gestures_work_and_show_a_message(engine, monkeypatch):
    pressed = []
    monkeypatch.setattr(macos, "play_pause", lambda: pressed.append(True))
    Tracker.hand = make_thumb(tucked=True)
    engine.start()
    wait_for(lambda: engine.message)
    assert engine.message == "Play/pause" and pressed == [True]


def test_pausing_from_the_menu_and_by_hand(engine):
    engine.start()
    engine.set_paused(True)
    wait_for(lambda: engine.paused)
    Tracker.hand = make_peace()
    wait_for(lambda: not engine.paused)


def test_new_settings_apply_while_running(engine, monkeypatch):
    opened = []
    monkeypatch.setattr(macos, "open_claude", lambda: opened.append(True))
    engine.start()
    wait_for(lambda: engine.watching)
    engine.apply(Settings(fist="open_claude", hold_seconds=0.2))
    Tracker.hand = make_thumb(tucked=True)
    wait_for(lambda: opened)


def test_pictures_are_only_kept_while_wanted(engine):
    engine.start()
    wait_for(lambda: engine.watching)
    assert engine.preview is None
    engine.preview_wanted = True
    wait_for(lambda: engine.preview is not None)
    assert engine.preview.any()  # the status text
    engine.preview_wanted = False
    wait_for(lambda: engine.preview is None)


def test_camera_failure_is_explained(engine, camera, monkeypatch):
    monkeypatch.setattr(engine_module, "CAMERA_PATIENCE", 0.1)
    camera.works = False
    engine.start()
    wait_for(lambda: engine.error)
    assert "Privacy & Security > Camera" in engine.error
    wait_for(lambda: not engine.is_on)
    assert camera.released


def test_missed_pictures_do_not_stop_it(engine, camera):
    engine.start()
    wait_for(lambda: engine.watching)
    camera.works = False
    time.sleep(0.2)
    camera.works = True
    time.sleep(0.1)
    assert engine.is_on and engine.error is None


def test_denied_camera_access_is_explained(engine, monkeypatch):
    monkeypatch.setattr(engine_module, "camera_permission", lambda: 2)
    engine.start()
    wait_for(lambda: engine.error)
    assert "Privacy & Security > Camera" in engine.error
    wait_for(lambda: not engine.is_on)


def test_waits_while_macos_asks_about_the_camera(engine, monkeypatch):
    answer, asked = {"permission": 0}, []
    monkeypatch.setattr(engine_module, "camera_permission", lambda: answer["permission"])
    monkeypatch.setattr(engine_module, "ask_for_camera", lambda: asked.append(True))
    engine.start()
    time.sleep(0.3)
    assert engine.is_on and not engine.watching and asked == [True]
    answer["permission"] = 3
    wait_for(lambda: engine.watching)


def test_can_be_turned_off_while_macos_asks(engine, monkeypatch):
    monkeypatch.setattr(engine_module, "camera_permission", lambda: 0)
    monkeypatch.setattr(engine_module, "ask_for_camera", lambda: None)
    engine.start()
    engine.stop()
    assert not engine.is_on and engine.error is None


def test_stops_when_using_too_much_memory(engine, monkeypatch):
    monkeypatch.setattr(engine_module, "memory_mb", lambda: engine_module.MEMORY_LIMIT_MB + 1)
    engine.start()
    wait_for(lambda: engine.error)
    assert "too much memory" in engine.error


def test_recording_keeps_every_frame(camera, tmp_path):
    recorder = Recorder()
    engine = Engine(Settings(), recorder=recorder)
    engine.start()
    wait_for(lambda: engine.watching)
    time.sleep(0.05)
    engine.stop()
    assert len(np.load(recorder.save(tmp_path))["times"]) > 3


def test_rate_counter_settles_on_the_frame_rate():
    rate = RateCounter()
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


def test_memory_reading_follows_real_use():
    before = memory_mb()
    block = np.ones(50_000_000, np.uint8)
    assert 40 < memory_mb() - before < 60
    del block
