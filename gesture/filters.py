"""Smoothing for noisy hand positions."""

import math

import numpy as np


def _weight(cutoff, elapsed: float):
    rate = 2 * math.pi * cutoff * elapsed
    return rate / (rate + 1)


class OneEuroFilter:
    """Smooths strongly when still and lightly when moving fast, to limit lag."""

    def __init__(self, min_cutoff: float = 2.0, beta: float = 1.0) -> None:
        self.min_cutoff = min_cutoff  # lower is steadier when still
        self.beta = beta  # higher follows fast movement more closely
        self._value: np.ndarray | None = None
        self._speed = np.zeros(1)
        self._time = 0.0

    def __call__(self, value: np.ndarray, now: float) -> np.ndarray:
        if self._value is None:
            self._value, self._speed, self._time = value, np.zeros_like(value), now
            return value
        elapsed = now - self._time
        if elapsed <= 0:
            return self._value
        speed = (value - self._value) / elapsed
        self._speed = self._speed + _weight(1.0, elapsed) * (speed - self._speed)
        cutoff = self.min_cutoff + self.beta * float(np.linalg.norm(self._speed))
        self._value = self._value + _weight(cutoff, elapsed) * (value - self._value)
        self._time = now
        return self._value
