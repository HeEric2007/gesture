from types import SimpleNamespace

import AppKit
import numpy as np
import pytest

from gesture import __main__ as app
from gesture import macos, menubar, preview
from gesture.settings import Settings


@pytest.fixture
def engine():
    engine = SimpleNamespace(
        is_on=False, paused=False, watching=False, error=None, message="", preview=None,
        preview_wanted=False, settings=None,
    )

    def switch(is_on):
        engine.is_on = engine.watching = is_on

    engine.start = lambda: switch(True)
    engine.stop = lambda wait=True: switch(False)
    engine.set_paused = lambda paused: setattr(engine, "paused", paused)
    engine.apply = lambda settings: setattr(engine, "settings", settings)
    return engine


@pytest.fixture
def bar(engine, monkeypatch):
    AppKit.NSApplication.sharedApplication()
    monkeypatch.setattr(macos, "can_send_keys", lambda: True)
    bar = menubar.MenuBar(engine, Settings())
    yield bar
    AppKit.NSStatusBar.systemStatusBar().removeStatusItem_(bar.item)


def titles(bar):
    return [i.title() for i in bar.menu.itemArray() if i.title() and not i.isHidden()]


def click(bar, title):
    item = bar.menu.itemWithTitle_(title)
    item.target().call_(item)
    bar.refresh()


def test_every_state_looks_different(bar, engine):
    looks = {}

    def look(name):
        bar.refresh()
        assert menubar.state(engine) == name
        button = bar.item.button()
        looks[name] = (menubar.LOOKS[name][:2], button.toolTip())

    look("off")
    engine.is_on = True
    look("starting")
    engine.watching = True
    look("on")
    engine.paused = True
    look("paused")
    engine.is_on, engine.error = False, "Camera problem"
    look("error")
    assert len(set(looks.values())) == 5
    assert looks["error"][1] == "Camera problem"


def test_turning_on_and_off_from_the_menu(bar, engine):
    click(bar, "Turn On")
    assert engine.is_on and "Turn Off" in titles(bar)
    click(bar, "Turn Off")
    assert not engine.is_on and "Turn On" in titles(bar)


def test_pausing_from_the_menu(bar, engine):
    assert not bar.menu.itemWithTitle_("Pause").isEnabled()
    engine.start()
    bar.refresh()
    click(bar, "Pause")
    assert engine.paused
    click(bar, "Resume")
    assert not engine.paused


def test_actions_appear_next_to_the_icon(bar, engine):
    engine.start()
    engine.message = "Next song"
    bar.refresh()
    assert "Next song" in bar.item.button().title()
    engine.message = ""
    bar.refresh()
    assert "Next song" not in bar.item.button().title()


def test_the_reason_for_stopping_can_be_read(bar, engine):
    assert "What Happened…" not in titles(bar)
    engine.error = "Camera problem"
    bar.refresh()
    assert "What Happened…" in titles(bar)


def test_missing_keyboard_permission_is_offered(bar, monkeypatch):
    assert "Allow Song and Tab Control…" not in titles(bar)
    monkeypatch.setattr(macos, "can_send_keys", lambda: False)
    bar.refresh()
    assert "Allow Song and Tab Control…" in titles(bar)


def test_camera_pictures_keep_their_colors():
    frame = np.zeros((4, 6, 3), np.uint8)
    frame[1, 2] = (255, 0, 0)  # blue in OpenCV's order
    bitmap = preview.to_image(frame).representations()[0]
    pixels = np.frombuffer(bitmap.bitmapData(), np.uint8, count=72).reshape(4, 6, 3)
    assert pixels[1, 2].tolist() == [0, 0, 255]


def test_only_one_copy_can_run(tmp_path):
    first = app.lock(tmp_path / "running.lock")
    assert first and app.lock(tmp_path / "running.lock") is None
    first.close()
    assert app.lock(tmp_path / "running.lock")
