"""What each gesture does and how sensitive it is, saved between runs."""

import json
import math
from dataclasses import asdict, dataclass, fields
from pathlib import Path

PATH = Path.home() / "Library" / "Application Support" / "Gesture" / "settings.json"

_NOTHING = {"none": "Do nothing"}
_ONCE = {
    "play_pause": "Play or pause",
    "next_song": "Next song",
    "previous_song": "Previous song",
    "next_tab": "Next tab",
    "previous_tab": "Previous tab",
    "switch_app": "Switch app",
    "open_claude": "Open Claude",
} | _NOTHING
_SIDEWAYS = {"songs": "Change song", "tabs": "Switch tabs"} | _NOTHING

# The actions each gesture can be set to.
CHOICES = {
    "spin": {"volume": "Change volume"} | _NOTHING,
    "flick": _SIDEWAYS,
    "pinch": _SIDEWAYS,
    "three": _ONCE,
    "fist": _ONCE,
    "snap": _ONCE,
    "peace": {"pause": "Pause or resume"} | _NOTHING,
}
RANGES = {"volume_per_circle": (0.02, 0.2), "hold_seconds": (0.2, 1.5)}


@dataclass(frozen=True)
class Settings:
    spin: str = "volume"
    flick: str = "songs"
    pinch: str = "tabs"
    three: str = "open_claude"
    fist: str = "play_pause"
    snap: str = "switch_app"
    peace: str = "pause"
    volume_per_circle: float = 0.08  # natural spins are two or three circles a second
    hold_seconds: float = 0.4
    show_messages: bool = True


def load(path: Path = PATH) -> Settings:
    """Read the saved settings, using the default for anything missing or invalid."""
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        return Settings()
    if not isinstance(saved, dict):
        return Settings()
    names = {field.name for field in fields(Settings)}
    return Settings(**{k: v for k, v in saved.items() if k in names and _is_valid(k, v)})


def _is_valid(name: str, value: object) -> bool:
    if name in CHOICES:
        return isinstance(value, str) and value in CHOICES[name]
    if name in RANGES:
        low, high = RANGES[name]
        is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
        return is_number and math.isfinite(value) and low <= value <= high
    return isinstance(value, bool)


def save(settings: Settings, path: Path = PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(asdict(settings), indent=2) + "\n")
    partial.replace(path)
