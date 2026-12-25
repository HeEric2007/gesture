"""Control macOS with hand gestures. Press q or Esc in the video window to quit."""

import argparse
import sys
import time

import cv2

from gesture import settings
from gesture.controller import Controller
from gesture.memory import memory_mb
from gesture.overlay import draw_message, draw_status
from gesture.recording import Recorder
from gesture.tracking import HandTracker

WINDOW = "Gesture"
MESSAGE_SECONDS = 1.0
CAMERA_PATIENCE = 5.0  # seconds without a picture before giving up
MEMORY_LIMIT_MB = 1000  # normal use is a few hundred
CAMERA_HELP = (
    "Could not get a picture from the camera. Allow the app you are running this from "
    "in System Settings > Privacy & Security > Camera, then quit and reopen it. "
    "If you have more than one camera, try --camera 1."
)


class RateCounter:
    """Smoothed frames per second."""

    def __init__(self) -> None:
        self.fps = 0.0
        self._last: float | None = None

    def tick(self, now: float) -> float:
        if self._last is not None and now > self._last:
            rate = 1 / (now - self._last)
            self.fps = rate if not self.fps else 0.9 * self.fps + 0.1 * rate
        self._last = now
        return self.fps


def run(
    camera: cv2.VideoCapture, tracker: HandTracker, recorder: Recorder | None = None
) -> None:
    rate = RateCounter()
    controller = Controller(settings.load())
    message, message_until = "", 0.0
    memory_checked = 0.0
    picture_at = time.monotonic()
    while True:
        ok, frame = camera.read()
        if not ok:  # a busy Mac can miss a few pictures
            if time.monotonic() - picture_at > CAMERA_PATIENCE:
                raise RuntimeError(CAMERA_HELP)
            time.sleep(0.05)
            continue
        picture_at = time.monotonic()
        frame = cv2.flip(frame, 1)  # mirror, so it moves the way you do

        start = time.monotonic()
        hand = tracker.find(frame, start)
        tracking_ms = (time.monotonic() - start) * 1000

        if start - memory_checked > 1:
            memory_checked = start
            if memory_mb() > MEMORY_LIMIT_MB:
                raise RuntimeError("Stopped because Gesture was using too much memory.")

        if recorder:
            recorder.add(start, hand.points if hand else None)
        result = controller.update(hand.points if hand else None, start)
        if result:
            message, message_until = result, start + MESSAGE_SECONDS

        if hand:
            controller.draw(frame, hand)
        if start < message_until:
            draw_message(frame, message)
        found = f"{hand.side} hand" if hand else "No hand"
        fps = rate.tick(time.monotonic())
        draw_status(
            frame,
            f"{fps:.0f} FPS   Tracking {tracking_ms:.0f} ms   {found}"
            + ("   PAUSED: hold a peace sign to resume" if controller.paused else ""),
        )
        cv2.imshow(WINDOW, frame)

        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            print("Stopped because q or Esc was pressed.")
            return
        if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            print("Stopped because the video window was closed.")
            return


def main() -> int:
    parser = argparse.ArgumentParser(prog="gesture", description=__doc__)
    parser.add_argument("--camera", type=int, default=0, help="camera number (default: 0)")
    parser.add_argument(
        "--record", action="store_true", help="save joint positions (never video) for tuning"
    )
    args = parser.parse_args()
    recorder = Recorder() if args.record else None

    with HandTracker() as tracker:
        camera = cv2.VideoCapture(args.camera, cv2.CAP_AVFOUNDATION)
        try:
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            run(camera, tracker, recorder)
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            pass
        finally:
            camera.release()
            cv2.destroyAllWindows()
            if recorder and (path := recorder.save()):
                print(f"Saved joint positions to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
