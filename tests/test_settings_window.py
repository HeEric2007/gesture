import AppKit
import pytest

from gesture.settings import CHOICES, Settings
from gesture.settings_window import SettingsWindow


@pytest.fixture
def calls():
    return {"changes": [], "saves": [], "power": []}


def make(calls, settings=Settings()):
    AppKit.NSApplication.sharedApplication()
    return SettingsWindow(
        settings,
        on_change=calls["changes"].append,
        on_power=lambda: calls["power"].append(True),
        on_camera=lambda: None,
        on_save=calls["saves"].append,
    )


def use(control):
    control.sendAction_to_(control.action(), control.target())


@pytest.mark.parametrize("name", CHOICES)
def test_every_choice_can_be_picked(calls, name):
    window = make(calls)
    for index, choice in reversed(list(enumerate(CHOICES[name]))):
        window.popups[name].selectItemAtIndex_(index)
        use(window.popups[name])
        assert getattr(window.settings, name) == choice
    assert window.settings == Settings(**{name: next(iter(CHOICES[name]))})


def test_saved_settings_are_shown(calls):
    window = make(calls, Settings(fist="next_tab", hold_seconds=1.0, show_messages=False))
    assert window.popups["fist"].titleOfSelectedItem() == "Next tab"
    assert window.sliders["hold_seconds"].doubleValue() == 1.0
    assert not window.messages.state()


def test_sliding_applies_at_once_but_saves_once(calls):
    window = make(calls)
    slider = window.sliders["volume_per_circle"]
    for value in (0.1, 0.104, 0.12, 0.15):
        slider.setDoubleValue_(value)
        use(slider)
    assert [s.volume_per_circle for s in calls["changes"]] == [0.1, 0.12, 0.15]
    assert calls["saves"] == []
    AppKit.NSRunLoop.currentRunLoop().runUntilDate_(
        AppKit.NSDate.dateWithTimeIntervalSinceNow_(0.6)
    )
    assert [s.volume_per_circle for s in calls["saves"]] == [0.15]


def test_quitting_saves_a_waiting_change_once(calls):
    window = make(calls)
    window.save_now()
    assert calls["saves"] == []
    window.messages.setState_(0)
    use(window.messages)
    window.save_now()
    window.save_now()
    assert calls["saves"] == [Settings(show_messages=False)]


def test_defaults_can_be_restored(calls):
    window = make(calls, Settings(three="none", hold_seconds=0.9))
    assert window.reset.isEnabled()
    use(window.reset)
    assert calls["changes"] == [Settings()]
    assert window.popups["three"].titleOfSelectedItem() == "Open Claude"
    assert not window.reset.isEnabled()


def test_the_main_switch_follows_the_engine(calls):
    window = make(calls)
    window.show_status(True, "Gesture is on")
    assert window.power.state()
    use(window.power)
    assert calls["power"] == [True]
    window.show_status(False, "Gesture is off")
    assert not window.power.state()


def test_clicking_a_switch_flips_it(calls):
    window = make(calls)
    window.messages.performClick_(None)
    assert not window.messages.state()
    assert calls["changes"] == [Settings(show_messages=False)]


def test_everything_fits_in_the_window(calls):
    window = make(calls)
    window.window.contentView().layoutSubtreeIfNeeded()
    for popup in window.popups.values():
        needed = popup.attributedTitle().size().width
        assert needed + 30 < popup.frame().size.width
    assert window.window.frame().size.height < 760

    def labels(view):
        for child in view.subviews():
            if isinstance(child, AppKit.NSTextField):
                yield child
            yield from labels(child)

    for label in labels(window.window.contentView()):
        assert label.frame().size.width >= label.intrinsicContentSize().width, label.stringValue()
