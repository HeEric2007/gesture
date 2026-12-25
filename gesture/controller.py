"""Turn hand positions into macOS actions."""

from collections.abc import Callable

import numpy as np

from gesture import macos
from gesture.flick import FlickDetector
from gesture.hold import HoldDetector
from gesture.overlay import draw_flick, draw_hand, draw_hold, draw_spin
from gesture.pinch import PinchDetector
from gesture.poses import (
    INDEX_TIP,
    THUMB_TIP,
    is_closed_fist,
    is_opened,
    is_peace_sign,
    is_three_fingers,
)
from gesture.settings import Settings
from gesture.spin import SpinDetector
from gesture.tracking import Hand
from gesture.volume import VolumeKnob

PAUSE_EXTRA = 0.2  # pausing takes a slightly longer hold than other actions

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
        self._three = HoldDetector(is_three_fingers, 0, is_closed_fist)
        self._fist = HoldDetector(is_closed_fist, 0, is_opened)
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

        dragged = settings.pinch != "none" and self._pinch.update(points, now)
        if self._pinch.active:
            points = None  # a pinch can look like a fist or a pointing finger
            self._flick.reset()  # or like a hand that vanished during a flick
        turned = settings.spin != "none" and self._spin.update(points, now)
        flicked = settings.flick != "none" and self._flick.update(points, now)
        # A spin must end first, or it would use up the hold.
        held = None if self._spin.active else points
        three = settings.three != "none" and self._three.update(held, now)
        fist = settings.fist != "none" and self._fist.update(held, now)

        try:
            if turned:
                return f"Volume {self._knob.turn(turned):.0%}"
            if self._spin.active:
                return None
            self._knob.release()
            if flicked:
                return _perform(SIDEWAYS[settings.flick][flicked])
            if dragged:
                return _perform(SIDEWAYS[settings.pinch][dragged])
            if three:
                return _perform(settings.three)
            if fist:
                return _perform(settings.fist)
        except macos.ActionError as error:
            return str(error)
        return None

    def draw(self, frame: np.ndarray, hand: Hand) -> None:
        """Draw the hand and the state of the gesture it is making."""
        draw_hand(frame, hand)
        holding = max(self._three.progress, self._fist.progress, self._peace.progress)
        index, thumb = hand.points[INDEX_TIP], hand.points[THUMB_TIP]
        if holding and not self._spin.active:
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


def _perform(action: str) -> str:
    perform: Callable[[], None] = getattr(macos, action)
    perform()
    return MESSAGES[action]
