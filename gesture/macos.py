"""macOS actions: volume, media keys, keyboard shortcuts, and opening pages."""

import ctypes
import subprocess
import time

import AppKit
import Quartz

CLAUDE_URL = "https://claude.ai/new"


class ActionError(RuntimeError):
    """macOS refused or could not perform an action."""


# --- Volume (CoreAudio) -----------------------------------------------------


def _fourcc(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


class _Address(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


_SYSTEM_OBJECT = 1
_DEFAULT_OUTPUT = _Address(_fourcc("dOut"), _fourcc("glob"), 0)
_MAIN_VOLUME = _Address(_fourcc("vmvc"), _fourcc("outp"), 0)

_audio = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
_audio.AudioObjectGetPropertyData.argtypes = [
    ctypes.c_uint32,
    ctypes.POINTER(_Address),
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_uint32),
    ctypes.c_void_p,
]
_audio.AudioObjectGetPropertyData.restype = ctypes.c_int32
_audio.AudioObjectSetPropertyData.argtypes = [
    ctypes.c_uint32,
    ctypes.POINTER(_Address),
    ctypes.c_uint32,
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_void_p,
]
_audio.AudioObjectSetPropertyData.restype = ctypes.c_int32


def _read(device: int, address: _Address, value) -> None:
    size = ctypes.c_uint32(ctypes.sizeof(value))
    status = _audio.AudioObjectGetPropertyData(
        device, ctypes.byref(address), 0, None, ctypes.byref(size), ctypes.byref(value)
    )
    if status:
        raise ActionError(
            f"Could not read the output volume (CoreAudio error {status}). "
            "Some HDMI and USB outputs have no software volume."
        )


def _output_device() -> int:
    # Looked up every time so that switching to headphones just works.
    device = ctypes.c_uint32()
    _read(_SYSTEM_OBJECT, _DEFAULT_OUTPUT, device)
    return device.value


def get_volume() -> float:
    """Return the output volume from 0.0 to 1.0."""
    volume = ctypes.c_float()
    _read(_output_device(), _MAIN_VOLUME, volume)
    return volume.value


def set_volume(level: float) -> None:
    """Set the output volume, clamped to 0.0-1.0."""
    volume = ctypes.c_float(min(1.0, max(0.0, level)))
    status = _audio.AudioObjectSetPropertyData(
        _output_device(),
        ctypes.byref(_MAIN_VOLUME),
        0,
        None,
        ctypes.sizeof(volume),
        ctypes.byref(volume),
    )
    if status:
        raise ActionError(f"Could not set the output volume (CoreAudio error {status}).")


# --- Keyboard and media keys (Quartz) ---------------------------------------

_CONTROL = Quartz.kCGEventFlagMaskControl
_SHIFT = Quartz.kCGEventFlagMaskShift

_COMMAND = Quartz.kCGEventFlagMaskCommand

_KEY_TAB, _KEY_COMMAND = 48, 55
_MEDIA_PLAY, _MEDIA_NEXT, _MEDIA_PREVIOUS = 16, 17, 18


def can_send_keys() -> bool:
    return bool(Quartz.CGPreflightPostEventAccess())


def request_key_access() -> bool:
    """Show the macOS permission prompt if access has not been granted."""
    return bool(Quartz.CGRequestPostEventAccess())


def _require_key_access() -> None:
    # Without permission macOS silently drops events, so fail loudly instead.
    if not can_send_keys():
        raise ActionError("Accessibility permission is needed to send keys.")


def _press(key: int, flags: int) -> None:
    _require_key_access()
    for is_down in (True, False):
        _send_key(key, is_down, flags)


def _send_key(key: int, is_down: bool, flags: int) -> None:
    event = Quartz.CGEventCreateKeyboardEvent(None, key, is_down)
    Quartz.CGEventSetFlags(event, flags)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)


def _press_media(key: int) -> None:
    _require_key_access()
    for state in (0xA, 0xB):  # down, up
        event = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            AppKit.NSEventTypeSystemDefined,
            (0, 0),
            state << 8,
            0,
            0,
            None,
            8,  # media key subtype
            (key << 16) | (state << 8),
            -1,
        )
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event.CGEvent())


def play_pause() -> None:
    _press_media(_MEDIA_PLAY)


def next_song() -> None:
    _press_media(_MEDIA_NEXT)


def previous_song() -> None:
    _press_media(_MEDIA_PREVIOUS)


def next_tab() -> None:
    _press(_KEY_TAB, _CONTROL)


def previous_tab() -> None:
    _press(_KEY_TAB, _CONTROL | _SHIFT)


def switch_app() -> None:
    """Go to the app used before this one, like a quick Command-Tab."""
    _require_key_access()
    # macOS switches when Command is let go, so it has to be pressed for real.
    for key, is_down, flags in (
        (_KEY_COMMAND, True, _COMMAND),
        (_KEY_TAB, True, _COMMAND),
        (_KEY_TAB, False, _COMMAND),
        (_KEY_COMMAND, False, 0),
    ):
        _send_key(key, is_down, flags)
        time.sleep(0.01)


# --- Apps -------------------------------------------------------------------


def open_claude() -> None:
    """Open Claude in Google Chrome, whatever the default browser is."""
    result = subprocess.run(
        ["/usr/bin/open", "-a", "Google Chrome", CLAUDE_URL],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ActionError(result.stderr.strip() or "Could not open Google Chrome.")
