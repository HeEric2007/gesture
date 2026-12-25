"""Record hand joints, never video, to tune gestures on real movement."""

from datetime import datetime
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parent.parent / "recordings"


class Recorder:
    def __init__(self) -> None:
        self._times: list[float] = []
        self._points: list[np.ndarray] = []

    def add(self, seconds: float, points: np.ndarray | None) -> None:
        self._times.append(seconds)
        self._points.append(np.full((21, 3), np.nan) if points is None else points)

    def save(self, folder: Path = FOLDER) -> Path | None:
        """Save the recording and return its path, or None if it is empty."""
        if not self._times:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now():%Y-%m-%d-%H%M%S}.npz"
        np.savez_compressed(path, times=self._times, points=self._points)
        return path
