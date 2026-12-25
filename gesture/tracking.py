"""Find a hand and its 21 joints in camera frames."""

import hashlib
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"


@dataclass(frozen=True)
class Hand:
    points: np.ndarray  # 21 rows of x, y, z in pixels; smaller z is closer
    side: str  # the user's "Left" or "Right" hand


def ensure_model(path: Path = MODEL_PATH) -> Path:
    """Return the model file, downloading it the first time (8 MB)."""
    if not path.exists():
        print("Downloading the hand tracking model (8 MB, first run only)...")
        with urllib.request.urlopen(MODEL_URL, timeout=30) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise RuntimeError("The downloaded model is damaged. Please try again.")
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".partial")
        partial.write_bytes(data)
        partial.replace(path)
    return path


class HandTracker:
    """Tracks one hand, on the GPU when possible."""

    def __init__(self, model: Path | None = None, use_gpu: bool = True) -> None:
        model = model or ensure_model()
        self.device = "GPU" if use_gpu else "CPU"
        try:
            self._landmarker = self._create(model)
        except (RuntimeError, ValueError, NotImplementedError) as error:
            if not use_gpu:
                raise
            print(f"GPU tracking is unavailable, using the CPU instead: {error}")
            self.device = "CPU"
            self._landmarker = self._create(model)
        self._last_ms = -1

    def _create(self, model: Path) -> vision.HandLandmarker:
        delegate = getattr(BaseOptions.Delegate, self.device)
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model), delegate=delegate),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
        )
        return vision.HandLandmarker.create_from_options(options)

    def find(self, frame: np.ndarray, seconds: float) -> Hand | None:
        """Find the hand in a mirrored BGR frame captured at the given time."""
        # MediaPipe requires every timestamp to be later than the one before.
        self._last_ms = max(self._last_ms + 1, int(seconds * 1000))
        if self.device == "GPU":  # GPUs work with four-channel images
            pixels = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            image = mp.Image(image_format=mp.ImageFormat.SRGBA, data=pixels)
        else:
            pixels = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=pixels)
        result = self._landmarker.detect_for_video(image, self._last_ms)
        if not result.hand_landmarks:
            return None
        height, width = frame.shape[:2]
        points = np.array([(p.x, p.y, p.z) for p in result.hand_landmarks[0]])
        points *= (width, height, width)
        # The frame is mirrored, so MediaPipe names the opposite hand.
        side = "Left" if result.handedness[0][0].category_name == "Right" else "Right"
        return Hand(points, side)

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *_) -> None:
        self.close()
