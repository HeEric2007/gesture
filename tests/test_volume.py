import pytest

from gesture import macos
from gesture.volume import VolumeKnob

PER_CIRCLE = 0.08


@pytest.fixture
def speaker(monkeypatch):
    state = {"level": 0.5}
    monkeypatch.setattr(macos, "get_volume", lambda: state["level"])
    monkeypatch.setattr(macos, "set_volume", lambda level: state.update(level=level))
    return state


def test_clockwise_is_louder(speaker):
    knob = VolumeKnob(PER_CIRCLE)
    knob.turn(360)
    assert speaker["level"] == pytest.approx(0.5 + PER_CIRCLE)
    knob.turn(-720)
    assert speaker["level"] == pytest.approx(0.5 - PER_CIRCLE)


def test_volume_stops_at_the_limits(speaker):
    knob = VolumeKnob(PER_CIRCLE)
    knob.turn(36000)
    assert speaker["level"] == 1
    knob.turn(-360)  # reacts at once instead of unwinding the extra turns
    assert speaker["level"] == pytest.approx(1 - PER_CIRCLE)


def test_next_spin_starts_from_the_current_volume(speaker):
    knob = VolumeKnob(PER_CIRCLE)
    knob.turn(360)
    knob.release()
    speaker["level"] = 0.2
    assert knob.turn(360) == pytest.approx(0.2 + PER_CIRCLE)
