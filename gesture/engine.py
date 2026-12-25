"""Watch the camera on a background thread and act on gestures."""

import queue
import threading
import time
from collections.abc import Callable

import cv2
import numpy as np
import objc

from gesture.controller import Controller
from gesture.memory import memory_mb
from gesture.overlay import draw_message, draw_status
from gesture.recording import Recorder
from gesture.settings import Settings
from gesture.tracking import HandTracker

MESSAGE_SECONDS = 1.2
CAMERA_PATIENCE = 5.0  # seconds without a picture before giving up
MEMORY_LIMIT_MB = 1000  # normal use is a few hundred
CAMERA_HELP = (
    "Could not get a picture from the camera. Allow Gesture, or the app you started it "
    "from, in System Settings > Privacy & Security > Camera, then quit and reopen it. "
    "If you have more than one camera, try --camera 1."
)
_NOT_ASKED, _ALLOWED = 0, 3  # AVAuthorizationStatus

objc.registerMetaDataForSelector(
    b"AVCaptureDevice",
    b"requestAccessForMediaType:completionHandler:",
    {
        "arguments": {
            3: {
                "callable": {
                    "retval": {"type": b"v"},
                    "arguments": {0: {"type": b"^v"}, 1: {"type": b"Z"}},
                }
            }
        }
    },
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


def _capture_device():
    objc.loadBundle(
        "AVFoundation",
        {},
        "/System/Library/Frameworks/AVFoundation.framework",
        scan_classes=False,
    )
    return objc.lookUpClass("AVCaptureDevice")


def camera_permission() -> int:
    return _capture_device().authorizationStatusForMediaType_("vide")


def ask_for_camera() -> None:
    """Show the macOS camera question. The answer appears in camera_permission()."""
    _capture_device().requestAccessForMediaType_completionHandler_("vide", lambda _: None)


def open_camera(number: int) -> cv2.VideoCapture:
    camera = cv2.VideoCapture(number, cv2.CAP_AVFOUNDATION)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return camera


class Engine:
    """Call these methods from the main thread. The camera is only on while `is_on`."""

    def __init__(
        self, settings: Settings, camera_number: int = 0, recorder: Recorder | None = None
    ) -> None:
        self.error: str | None = None  # why it stopped by itself
        self.preview_wanted = False
        self.preview: np.ndarray | None = None  # the newest drawn frame
        self.watching = False  # whether pictures are arriving
        self._number = camera_number
        self._recorder = recorder
        self._controller = Controller(settings)
        self._changes: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._message, self._message_until = "", 0.0
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def is_on(self) -> bool:
        alive = self._thread is not None and self._thread.is_alive()
        return alive and not self._stopping.is_set()

    @property
    def paused(self) -> bool:
        return self.is_on and self._controller.paused

    @property
    def message(self) -> str:
        """What the last gesture did, for a moment after it happened."""
        return self._message if time.monotonic() < self._message_until else ""

    def start(self) -> None:
        if self.is_on:
            return
        self.error = None
        if self._thread:  # still closing the camera from last time
            self._thread.join(timeout=10)
        self._stopping.clear()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()

    def stop(self, wait: bool = True) -> None:
        """Turn the camera off, which takes a moment to finish."""
        self._stopping.set()
        if wait and self._thread:
            self._thread.join(timeout=10)

    def apply(self, settings: Settings) -> None:
        self._change(lambda: self._controller.apply(settings))

    def set_paused(self, paused: bool) -> None:
        self._change(lambda: self._controller.set_paused(paused))

    def _change(self, change: Callable[[], None]) -> None:
        # Changes wait for the next frame, so they never interrupt a gesture halfway.
        self._changes.put(change)

    def _make_changes(self) -> None:
        while not self._changes.empty():
            self._changes.get()()

    def _wait_for_permission(self) -> None:
        if camera_permission() == _NOT_ASKED:
            ask_for_camera()
        while camera_permission() == _NOT_ASKED and not self._stopping.is_set():
            time.sleep(0.2)
        if camera_permission() not in (_NOT_ASKED, _ALLOWED):
            raise RuntimeError(CAMERA_HELP)

    def _work(self) -> None:
        camera = None
        try:
            self._wait_for_permission()
            if self._stopping.is_set():
                return
            with HandTracker() as tracker:
                camera = open_camera(self._number)
                self._controller.reset()
                self._watch(camera, tracker)
        except Exception as error:  # shown to the user instead of stopping silently
            self.error = str(error) or type(error).__name__
        finally:
            if camera:
                camera.release()
            self.watching = False
            self.preview = None
            self._message_until = 0.0

    def _watch(self, camera: cv2.VideoCapture, tracker: HandTracker) -> None:
        rate = RateCounter()
        memory_checked = 0.0
        picture_at = time.monotonic()
        while not self._stopping.is_set():
            with objc.autorelease_pool():
                ok, frame = camera.read()
                now = time.monotonic()
                if not ok:  # a busy Mac can miss a few pictures
                    if now - picture_at > CAMERA_PATIENCE:
                        raise RuntimeError(CAMERA_HELP)
                    time.sleep(0.05)
                    continue
                picture_at = now
                self.watching = True
                if now - memory_checked > 1:
                    memory_checked = now
                    if memory_mb() > MEMORY_LIMIT_MB:
                        raise RuntimeError("Stopped because Gesture was using too much memory.")
                self._handle(cv2.flip(frame, 1), tracker, now, rate)

    def _handle(
        self, frame: np.ndarray, tracker: HandTracker, now: float, rate: RateCounter
    ) -> None:
        """Handle one mirrored frame, so it moves the way the user does."""
        self._make_changes()
        hand = tracker.find(frame, now)
        tracking_ms = (time.monotonic() - now) * 1000
        points = hand.points if hand else None
        if self._recorder:
            self._recorder.add(now, points)
        if result := self._controller.update(points, now):
            self._message, self._message_until = result, now + MESSAGE_SECONDS

        fps = rate.tick(now)
        if not self.preview_wanted:
            self.preview = None
            return
        if hand:
            self._controller.draw(frame, hand)
        if self.message:
            draw_message(frame, self.message)
        found = f"{hand.side} hand" if hand else "No hand"
        paused = "   PAUSED: hold a peace sign to resume" if self._controller.paused else ""
        draw_status(frame, f"{fps:.0f} FPS   Tracking {tracking_ms:.0f} ms   {found}{paused}")
        self.preview = frame
