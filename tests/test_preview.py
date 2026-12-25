import numpy as np
import pytest

from gesture import __main__ as app
from gesture import overlay
from gesture.tracking import Hand


def test_rate_counter_settles_on_the_frame_rate():
    rate = app.RateCounter()
    assert rate.tick(0) == 0
    for frame in range(1, 100):
        rate.tick(frame / 30)
    assert rate.fps == pytest.approx(30)


def test_drawing_survives_a_hand_partly_off_screen():
    frame = np.zeros((100, 100, 3), np.uint8)
    points = np.linspace((-50, -50, 0), (150, 150, 0), 21)
    overlay.draw_hand(frame, Hand(points, "Left"))
    overlay.draw_status(frame, "30 FPS")
    assert frame.any()


def test_camera_failure_is_explained():
    class NoCamera:
        def read(self):
            return False, None

    with pytest.raises(RuntimeError, match="Privacy & Security > Camera"):
        app.run(NoCamera(), tracker=None)
