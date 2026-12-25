"""Turn hand positions into macOS actions."""

import math
from collections.abc import Callable

import numpy as np

from gesture import macos
from gesture.flick import FlickDetector
from gesture.hold import HoldDetector
from gesture.overlay import draw_flick, draw_hand, draw_hold, draw_spin
from gesture.pinch import PinchDetector
from gesture.poses import (
    INDEX_TIP,
    MIDDLE,
    THUMB_TIP,
    is_closed_fist,
    is_opened,
    is_peace_sign,
    is_three_fingers,
)
from gesture.settings import Settings
from gesture.snap import SnapDetector
from gesture.spin import SpinDetector
from gesture.tracking import Hand
from gesture.volume import VolumeKnob

PINCH_MEMORY = 1.5  # seconds after a pinch in which its drags could still look like a circle
PAUSE_EXTRA = 0.2  # pausing takes a slightly longer hold than other actions
FIST_MOVE = 0.15  # a busy hand often looks like a fist, but a real one is held this still

MESSAGES = {
    "play_pause": "Play/pause",
    "next_song": "Next song",
    "previous_song": "Previous song",
    "next_tab": "Next tab",
    "previous_tab": "Previous tab",
    "switch_app": "Switch app",
    "open_claude": "Claude",
}
SIDEWAYS = {
    "songs": {1: "next_song", -1: "previous_song"},
    "tabs": {1: "next_tab", -1: "previous_tab"},
}


class Controller:
    def __init__(self, settings: Settings = Settings()) -> None:
        self.paused = False
        self._knob = VolumeKnob()
        self._spin = SpinDetector()
        self._flick = FlickDetector()
        self._pinch = PinchDetector()
        self._snap = SnapDetector()
        self._three = HoldDetector(is_three_fingers, 0, is_closed_fist)
        self._fist = HoldDetector(is_closed_fist, 0, is_opened, FIST_MOVE)
        self._peace = HoldDetector(is_peace_sign, 0, is_closed_fist)
        self.apply(settings)

    def apply(self, settings: Settings) -> None:
        """Use new settings from now on."""
        self._settings = settings
        self._knob.per_circle = settings.volume_per_circle
        self._three.seconds = self._fist.seconds = settings.hold_seconds
        self._peace.seconds = settings.hold_seconds + PAUSE_EXTRA
        self._forget()

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self._forget()

    def reset(self) -> None:
        self._peace.reset()
        self.set_paused(False)

    def _forget(self) -> None:
        self._snap.reset()
        self._forget_others()

    def _forget_others(self) -> None:
        self._pinched_at = -math.inf
        for detector in (self._spin, self._flick, self._pinch, self._three, self._fist):
            detector.reset()
        self._knob.release()

    def update(self, points: np.ndarray | None, now: float) -> str | None:
        """Handle one frame and return what it did, if anything."""
        settings = self._settings
        held = None if self._spin.active else points
        if settings.peace != "none" and self._peace.update(held, now):
            self.set_paused(not self.paused)
            return "Paused" if self.paused else "Resumed"
        if self.paused:
            return None

        if settings.snap != "none":
            snapped = self._snap.update(None if self._busy else points, now)
            if snapped:
                return self._try(settings.snap)
            # Afterwards the hand points or pinches for a moment. Before the snap it must stay
            # free, since a pointing hand often rests its thumb on the middle finger.
            if self._snap.snapped:
                self._forget_others()
                return None

        dragged = 0
        if settings.pinch != "none" and not self._spin.active:
            dragged = self._pinch.update(points, now)
        if self._pinch.active:
            self._pinched_at = now
        turned = 0.0
        if settings.spin != "none":
            # A thumb near a circling finger looks like a pinch, so a clear circle wins.
            pinching = now - self._pinched_at < PINCH_MEMORY
            turned = self._spin.update(points, now, pinching)
        if self._spin.active:
            self._pinch.reset()
            dragged = 0
        if self._pinch.active:
            points = None  # a pinch can look like a fist
            self._flick.reset()  # or like a hand that vanished during a flick
        flicked = settings.flick != "none" and self._flick.update(points, now)
        # A spin must end first, or it would use up the hold.
        held = None if self._spin.active else points
        three = settings.three != "none" and self._three.update(held, now)
        fist = settings.fist != "none" and self._fist.update(held, now)

        if turned:
            return self._try("volume", turned)
        if self._spin.active:
            return None
        self._knob.release()
        if flicked:
            return self._try(SIDEWAYS[settings.flick][flicked])
        if dragged:
            return self._try(SIDEWAYS[settings.pinch][dragged])
        if three:
            return self._try(settings.three)
        if fist:
            return self._try(settings.fist)
        return None

    @property
    def _busy(self) -> bool:
        """Whether the hand is in the middle of a longer gesture."""
        turning = self._spin.active or abs(self._spin.progress) > 0.5
        return turning or self._pinch.active

    def _try(self, action: str, degrees: float = 0) -> str:
        """Do the action and return what to tell the user."""
        try:
            if action == "volume":
                return f"Volume {self._knob.turn(degrees):.0%}"
            perform: Callable[[], None] = getattr(macos, action)
            perform()
            return MESSAGES[action]
        except macos.ActionError as error:
            return str(error)

    def draw(self, frame: np.ndarray, hand: Hand) -> None:
        """Draw the hand and the state of the gesture it is making."""
        draw_hand(frame, hand)
        holding = max(self._three.progress, self._fist.progress, self._peace.progress)
        index, thumb = hand.points[INDEX_TIP], hand.points[THUMB_TIP]
        if self._snap.snapped or (self._snap.ready and not self._spin.pointing):
            draw_spin(frame, hand.points[MIDDLE + 3], 1, self._snap.snapped)
        elif holding and not self._spin.active:
            draw_hold(frame, hand.points, holding)
        elif self.paused or self._pinch.counted:
            pass  # nothing to do until the hand opens
        elif self._pinch.active:
            draw_flick(frame, index, 1)
            draw_flick(frame, index, -1)
        elif self._spin.pointing:
            draw_spin(frame, index, self._spin.progress, self._spin.active)
        elif self._flick.side:
            draw_flick(frame, thumb, self._flick.side)
