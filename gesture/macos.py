"""macOS actions: volume."""

import ctypes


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
