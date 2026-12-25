"""Control macOS with hand gestures. Press q or Esc in the video window to quit."""

import argparse
import sys
import time

import cv2

from gesture.flick import THUMB_TIP, FlickDetector
from gesture.hold import HoldDetector
from gesture.macos import (
    ActionError,
    next_song,
    next_tab,
    open_claude,
    play_pause,
    previous_song,
    previous_tab,
)
from gesture.memory import memory_mb
from gesture.overlay import (
    draw_flick,
    draw_hand,
    draw_hold,
    draw_message,
    draw_spin,
    draw_status,
)
from gesture.pinch import PinchDetector
from gesture.poses import is_closed_fist, is_opened, is_peace_sign, is_three_fingers
from gesture.recording import Recorder
from gesture.spin import INDEX_TIP, SpinDetector
from gesture.tracking import HandTracker
from gesture.volume import VolumeKnob

WINDOW = "Gesture"
MESSAGE_SECONDS = 1.0
HOLD_SECONDS = 0.4
PAUSE_SECONDS = 0.6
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
    spin = SpinDetector()
    knob = VolumeKnob()
    flick = FlickDetector()
    pinch = PinchDetector()
    three = HoldDetector(is_three_fingers, HOLD_SECONDS, is_closed_fist)
    fist = HoldDetector(is_closed_fist, HOLD_SECONDS, is_opened)
    peace = HoldDetector(is_peace_sign, PAUSE_SECONDS, is_closed_fist)
    paused = False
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
        points = hand.points if hand else None
        if peace.update(None if spin.active else points, start):
            paused = not paused
            message, message_until = "Paused" if paused else "Resumed", start + MESSAGE_SECONDS
            for detector in (spin, flick, pinch, three, fist):
                detector.reset()
        if paused:
            points = None  # nothing else counts until resumed
        dragged = pinch.update(points, start)
        if pinch.active:
            points = None  # a pinch can look like a fist or a pointing finger
            flick.reset()  # or like a hand that vanished during a flick
        turned = spin.update(points, start)
        flicked = flick.update(points, start)
        # A spin must end first, or it would use up the hold.
        held = None if spin.active else points
        claude = three.update(held, start)
        played = fist.update(held, start)
        if not spin.active:
            knob.release()
        result = None
        try:
            if turned:
                result = f"Volume {knob.turn(turned):.0%}"
            elif flicked and not spin.active:
                (next_song if flicked > 0 else previous_song)()
                result = "Next song" if flicked > 0 else "Previous song"
            elif dragged and not spin.active:
                (next_tab if dragged > 0 else previous_tab)()
                result = "Next tab" if dragged > 0 else "Previous tab"
            elif claude:
                open_claude()
                result = "Claude"
            elif played:
                play_pause()
                result = "Play/pause"
        except ActionError as error:
            result = str(error)
        if result:
            message, message_until = result, start + MESSAGE_SECONDS

        if hand:
            draw_hand(frame, hand)
            holding = max(three.progress, fist.progress, peace.progress)
            if holding and not spin.active:
                draw_hold(frame, hand.points, holding)
            elif paused or pinch.counted:
                pass  # nothing to do until the hand opens
            elif pinch.active:
                draw_flick(frame, hand.points[INDEX_TIP], 1)
                draw_flick(frame, hand.points[INDEX_TIP], -1)
            elif spin.pointing:
                draw_spin(frame, hand.points[INDEX_TIP], spin.progress, spin.active)
            elif flick.side:
                draw_flick(frame, hand.points[THUMB_TIP], flick.side)
        if start < message_until:
            draw_message(frame, message)
        found = f"{hand.side} hand" if hand else "No hand"
        fps = rate.tick(time.monotonic())
        draw_status(
            frame,
            f"{fps:.0f} FPS   Tracking {tracking_ms:.0f} ms   {found}"
            + ("   PAUSED: hold a peace sign to resume" if paused else ""),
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
