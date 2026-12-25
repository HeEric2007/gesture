"""Small helpers for building the native interface."""

from collections.abc import Callable

import AppKit
import objc


class Callback(AppKit.NSObject):
    """Lets a control call a Python function."""

    def initWithFunction_(self, function):
        self = objc.super(Callback, self).init()
        if self is not None:
            self.function = function
        return self

    def call_(self, sender):
        self.function(sender)


_callbacks: list[Callback] = []  # controls do not keep their targets alive


def connect(control, function: Callable) -> None:
    """Call function(control) when the control or menu item is used."""
    callback = Callback.alloc().initWithFunction_(function)
    _callbacks.append(callback)
    control.setTarget_(callback)
    control.setAction_("call:")


def repeat(seconds: float, function: Callable) -> AppKit.NSTimer:
    """Call function(timer) again and again, even while a menu is open."""
    callback = Callback.alloc().initWithFunction_(function)
    timer = AppKit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
        seconds, callback, "call:", None, True
    )
    timer.setTolerance_(seconds / 5)
    AppKit.NSRunLoop.mainRunLoop().addTimer_forMode_(timer, AppKit.NSRunLoopCommonModes)
    return timer


def once(seconds: float, function: Callable) -> AppKit.NSTimer:
    """Call function(timer) after a while."""
    callback = Callback.alloc().initWithFunction_(function)
    timer = AppKit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
        seconds, callback, "call:", None, False
    )
    AppKit.NSRunLoop.mainRunLoop().addTimer_forMode_(timer, AppKit.NSRunLoopCommonModes)
    return timer


def symbol(name: str, size: float, description: str = "") -> AppKit.NSImage:
    image = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, description)
    style = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(
        size, AppKit.NSFontWeightMedium
    )
    return image.imageWithSymbolConfiguration_(style)


def bring_forward(window: AppKit.NSWindow) -> None:
    AppKit.NSApp.activateIgnoringOtherApps_(True)
    window.makeKeyAndOrderFront_(None)
