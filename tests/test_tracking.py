import io

import numpy as np
import pytest

from gesture import tracking


def test_damaged_model_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tracking.urllib.request, "urlopen", lambda url, timeout: io.BytesIO(b"damaged")
    )
    path = tmp_path / "models" / "hand.task"
    with pytest.raises(RuntimeError, match="damaged"):
        tracking.ensure_model(path)
    assert not path.exists()


def test_existing_model_is_not_downloaded_again(tmp_path, monkeypatch):
    def fail(url, timeout):
        raise AssertionError("should not download")

    monkeypatch.setattr(tracking.urllib.request, "urlopen", fail)
    path = tmp_path / "hand.task"
    path.write_bytes(b"model")
    assert tracking.ensure_model(path) == path


class FakeLandmarker:
    def __init__(self, landmarks):
        self.landmarks = landmarks
        self.times = []

    def detect_for_video(self, image, time_ms):
        self.times.append(time_ms)

        class Result:
            hand_landmarks = self.landmarks
            handedness = [[type("Side", (), {"category_name": "Right"})]]

        return Result


def tracker_with(monkeypatch, tmp_path, landmarks):
    fake = FakeLandmarker(landmarks)
    monkeypatch.setattr(tracking.HandTracker, "_create", lambda self, model: fake)
    return tracking.HandTracker(tmp_path / "unused"), fake


def test_points_are_in_pixels(monkeypatch, tmp_path):
    point = type("Point", (), {"x": 0.5, "y": 0.25, "z": -0.1})
    tracker, _ = tracker_with(monkeypatch, tmp_path, [[point] * 21])
    hand = tracker.find(np.zeros((100, 200, 3), np.uint8), 0)
    assert hand.side == "Left"  # swapped because the frame is mirrored
    assert hand.points.shape == (21, 3)
    np.testing.assert_allclose(hand.points[0], (100, 25, -20))


def test_times_always_increase(monkeypatch, tmp_path):
    tracker, fake = tracker_with(monkeypatch, tmp_path, [])
    frame = np.zeros((10, 10, 3), np.uint8)
    for seconds in (1.0, 1.0, 1.0002, 2.0):
        assert tracker.find(frame, seconds) is None
    assert fake.times == [1000, 1001, 1002, 2000]


def test_falls_back_to_cpu(monkeypatch, tmp_path):
    def create(self, model):
        if self.device == "GPU":
            raise RuntimeError("no GPU")
        return FakeLandmarker([])

    monkeypatch.setattr(tracking.HandTracker, "_create", create)
    assert tracking.HandTracker(tmp_path / "unused").device == "CPU"
