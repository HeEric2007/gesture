"""Turn finger spins into volume changes."""

from gesture import macos


class VolumeKnob:
    def __init__(self, per_circle: float = 0.08) -> None:
        self.per_circle = per_circle
        self._level: float | None = None

    def turn(self, degrees: float) -> float:
        """Turn the knob, clockwise for louder, and return the new volume."""
        if self._level is None:
            self._level = macos.get_volume()
        level = self._level + degrees / 360 * self.per_circle
        self._level = min(1.0, max(0.0, level))
        macos.set_volume(self._level)
        return self._level

    def release(self) -> None:
        """Forget the level, since it may change before the next spin."""
        self._level = None
