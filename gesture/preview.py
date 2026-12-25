"""A window that shows the camera with the tracked hand drawn on it."""

import AppKit
import cv2
import numpy as np
import objc

from gesture import ui
from gesture.engine import Engine

WIDTH, HEIGHT = 800, 450


def to_image(frame: np.ndarray) -> AppKit.NSImage:
    """Copy a BGR frame into an image the interface can show."""
    frame = cv2.resize(frame, (1280, 720)) if frame.shape[1] > 1280 else frame
    height, width = frame.shape[:2]
    bitmap = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, width, height, 8, 3, False, False, AppKit.NSDeviceRGBColorSpace, width * 3, 24
    )
    target = np.frombuffer(bitmap.bitmapData(), np.uint8, count=height * width * 3)
    cv2.cvtColor(frame, cv2.COLOR_BGR2RGB, dst=target.reshape(height, width, 3))
    image = AppKit.NSImage.alloc().initWithSize_((width, height))
    image.addRepresentation_(bitmap)
    return image


class PreviewWindow:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._shown: np.ndarray | None = None
        style = (
            AppKit.NSWindowStyleMaskTitled
            | AppKit.NSWindowStyleMaskClosable
            | AppKit.NSWindowStyleMaskMiniaturizable
            | AppKit.NSWindowStyleMaskResizable
        )
        self.window = (
            AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0, 0), (WIDTH, HEIGHT)), style, AppKit.NSBackingStoreBuffered, False
            )
        )
        self.window.setTitle_("Gesture Camera")
        self.window.setReleasedWhenClosed_(False)
        self.window.setContentAspectRatio_((16, 9))
        self.window.setContentMinSize_((480, 270))
        self.window.setBackgroundColor_(AppKit.NSColor.blackColor())
        self._view = AppKit.NSImageView.alloc().initWithFrame_(((0, 0), (WIDTH, HEIGHT)))
        self._view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        self._view.setAutoresizingMask_(
            AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable
        )
        for direction in (0, 1):  # let the window be smaller than the picture
            self._view.setContentCompressionResistancePriority_forOrientation_(1, direction)
        self.window.contentView().addSubview_(self._view)
        self.window.center()

    def show(self) -> None:
        self._engine.preview_wanted = True
        ui.bring_forward(self.window)

    def refresh(self) -> None:
        """Show the newest frame. Drawing stops while the window is closed."""
        visible = bool(self.window.isVisible())
        self._engine.preview_wanted = visible
        if visible:
            self.window.setTitle_("Gesture Camera" if self._engine.is_on else "Gesture Camera (off)")
        frame = self._engine.preview if visible else None
        if frame is self._shown:
            return
        self._shown = frame
        with objc.autorelease_pool():
            self._view.setImage_(None if frame is None else to_image(frame))
