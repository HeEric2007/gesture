import pytest
import Quartz

from gesture import macos


@pytest.fixture
def posted(monkeypatch):
    """Capture events instead of sending them to macOS."""
    events = []
    monkeypatch.setattr(macos, "can_send_keys", lambda: True)
    monkeypatch.setattr(macos.Quartz, "CGEventPost", lambda tap, event: events.append(event))
    return events


CONTROL = Quartz.kCGEventFlagMaskControl
SHIFT = Quartz.kCGEventFlagMaskShift


@pytest.mark.parametrize(
    ("action", "key", "modifiers"),
    [
        (macos.next_tab, 48, CONTROL),
        (macos.previous_tab, 48, CONTROL | SHIFT),
        (macos.next_workspace, 124, CONTROL),
        (macos.previous_workspace, 123, CONTROL),
    ],
)
def test_shortcuts_press_and_release(posted, action, key, modifiers):
    action()
    assert [Quartz.CGEventGetType(e) for e in posted] == [
        Quartz.kCGEventKeyDown,
        Quartz.kCGEventKeyUp,
    ]
    for event in posted:
        code = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
        assert code == key
        assert Quartz.CGEventGetFlags(event) & (CONTROL | SHIFT) == modifiers


def test_keys_fail_loudly_without_permission(posted, monkeypatch):
    monkeypatch.setattr(macos, "can_send_keys", lambda: False)
    for action in (macos.next_tab, macos.next_workspace):
        with pytest.raises(macos.ActionError):
            action()
    assert posted == []
