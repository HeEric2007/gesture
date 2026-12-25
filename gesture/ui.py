"""Small helpers for building the native interface."""

from collections.abc import Callable

import AppKit
import objc
import Quartz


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


class Switch(AppKit.NSButton):
    """An on/off switch that is green whenever it is on.

    The macOS one turns gray while another window is in front, which looks like off.
    """

    SIZE = (38, 22)

    def init(self):
        self = objc.super(Switch, self).initWithFrame_(((0, 0), self.SIZE))
        if self is None:
            return None
        self.setButtonType_(AppKit.NSButtonTypePushOnPushOff)
        self.setBordered_(False)
        self.setTitle_("")
        self.setWantsLayer_(True)
        self.setLayerContentsRedrawPolicy_(AppKit.NSViewLayerContentsRedrawOnSetNeedsDisplay)
        width, height = self.SIZE
        self.track, self.knob = Quartz.CALayer.layer(), Quartz.CALayer.layer()
        self.track.setFrame_(((0, 0), self.SIZE))
        self.track.setCornerRadius_(height / 2)
        self.knob.setBounds_(((0, 0), (height - 4, height - 4)))
        self.knob.setCornerRadius_(height / 2 - 2)
        self.knob.setBackgroundColor_(AppKit.NSColor.whiteColor().CGColor())
        self.knob.setShadowOpacity_(0.2)
        self.knob.setShadowRadius_(1.5)
        self.knob.setShadowOffset_((0, -1))
        for layer in (self.track, self.knob):
            self.layer().addSublayer_(layer)
        self.widthAnchor().constraintEqualToConstant_(width).setActive_(True)
        self.heightAnchor().constraintEqualToConstant_(height).setActive_(True)
        return self

    def wantsUpdateLayer(self):
        return True

    def updateLayer(self):
        # Core Animation slides and fades these changes by itself.
        width, height = self.SIZE
        is_on = bool(self.state())
        color = AppKit.NSColor.systemGreenColor() if is_on else AppKit.NSColor.tertiaryLabelColor()
        self.track.setBackgroundColor_(color.CGColor())
        self.knob.setPosition_((width - height / 2 if is_on else height / 2, height / 2))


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


def explain(title: str, text: str) -> None:
    alert = AppKit.NSAlert.alloc().init()
    alert.setMessageText_(title)
    alert.setInformativeText_(text)
    AppKit.NSApp.activateIgnoringOtherApps_(True)
    alert.runModal()


def bring_forward(window: AppKit.NSWindow) -> None:
    AppKit.NSApp.activateIgnoringOtherApps_(True)
    window.makeKeyAndOrderFront_(None)
