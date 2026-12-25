import AppKit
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


def test_switching_apps_holds_command_around_tab(posted):
    macos.switch_app()
    command = Quartz.kCGEventFlagMaskCommand
    keys = [
        (
            Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode),
            Quartz.CGEventGetType(event),
            bool(Quartz.CGEventGetFlags(event) & command),
        )
        for event in posted
    ]
    assert keys == [
        (55, Quartz.kCGEventFlagsChanged, True),
        (48, Quartz.kCGEventKeyDown, True),
        (48, Quartz.kCGEventKeyUp, True),
        (55, Quartz.kCGEventFlagsChanged, False),
    ]


@pytest.mark.parametrize(
    ("action", "key"),
    [(macos.play_pause, 16), (macos.next_song, 17), (macos.previous_song, 18)],
)
def test_media_keys_press_and_release(posted, action, key):
    action()
    events = [AppKit.NSEvent.eventWithCGEvent_(e) for e in posted]
    assert [e.subtype() for e in events] == [8, 8]
    assert [e.data1() for e in events] == [(key << 16) | 0xA00, (key << 16) | 0xB00]


def test_keys_fail_loudly_without_permission(posted, monkeypatch):
    monkeypatch.setattr(macos, "can_send_keys", lambda: False)
    for action in (macos.next_tab, macos.switch_app, macos.play_pause):
        with pytest.raises(macos.ActionError):
            action()
    assert posted == []


def test_claude_opens_in_chrome(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        return macos.subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(macos.subprocess, "run", fake_run)
    macos.open_claude()
    assert calls == [["/usr/bin/open", "-a", "Google Chrome", macos.CLAUDE_URL]]
