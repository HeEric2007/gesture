"""Draw the pictures in the README: uv run python docs/make_images.py

The hands are made up, so nobody's camera picture is needed.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import AppKit
import cv2
import numpy as np
import Quartz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gesture import icons, menubar, overlay  # noqa: E402
from gesture.settings import Settings  # noqa: E402
from gesture.settings_window import SettingsWindow  # noqa: E402
from gesture.tracking import Hand  # noqa: E402

FOLDER = Path(__file__).parent / "images"
BASES = {"index": (-0.3, -0.95), "middle": (-0.05, -1.0), "ring": (0.18, -0.94), "little": (0.38, -0.8)}
LENGTHS = {
    "index": (0.42, 0.27, 0.21), "middle": (0.46, 0.3, 0.22),
    "ring": (0.42, 0.28, 0.21), "little": (0.31, 0.2, 0.18),
}
TUCKED = [(-0.24, -0.18), (-0.42, -0.45), (-0.27, -0.66), (-0.02, -0.66)]


def hand(up: dict, thumb=TUCKED, index=None) -> np.ndarray:
    """Joints for a hand with these fingers raised at these angles, in palm lengths."""
    points = [(0, 0), *thumb]
    for finger, (x, y) in BASES.items():
        if finger == "index" and index:
            points += [(x, y), *index]
        elif finger in up:
            points.append((x, y))
            angle = np.radians(up[finger])
            for length in LENGTHS[finger]:
                x, y = x + length * np.sin(angle), y - length * np.cos(angle)
                points.append((x, y))
        else:
            points += [(x, y), (x, y - 0.2), (x + 0.02, y + 0.03), (x + 0.02, y + 0.22)]
    return np.array(points, float)


def picture(name: str, points: np.ndarray, draw, message: str, center=(320, 330)) -> None:
    frame = np.zeros((450, 640, 3), np.uint8)
    frame[:] = np.linspace((58, 48, 44), (34, 28, 26), 450)[:, None]
    points = np.c_[points * 150 + center, np.zeros(21)]
    overlay.draw_hand(frame, Hand(points, "Right"))
    draw(frame, points)
    overlay.draw_message(frame, message)
    cv2.imwrite(str(FOLDER / f"{name}.png"), frame)


def save_png(bitmap: AppKit.NSBitmapImageRep, name: str) -> None:
    data = bitmap.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
    data.writeToFile_atomically_(str(FOLDER / f"{name}.png"), True)


def snapshot(view: AppKit.NSView) -> AppKit.NSBitmapImageRep:
    bitmap = view.bitmapImageRepForCachingDisplayInRect_(view.bounds())
    view.cacheDisplayInRect_toBitmapImageRep_(view.bounds(), bitmap)
    return bitmap


def draw_image(size: tuple[int, int], name: str, draw) -> None:
    """Draw with AppKit at double resolution, for sharp text on Retina screens."""
    bitmap = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, size[0] * 2, size[1] * 2, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0
    )
    bitmap.setSize_(size)
    context = AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(bitmap)
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(context)
    draw()
    AppKit.NSGraphicsContext.restoreGraphicsState()
    save_png(bitmap, name)


def wait(seconds: float) -> None:
    AppKit.NSRunLoop.currentRunLoop().runUntilDate_(
        AppKit.NSDate.dateWithTimeIntervalSinceNow_(seconds)
    )


def draw_settings() -> None:
    window = SettingsWindow(Settings(), *[lambda *_: None] * 4)
    window.show_status(True, "Gesture is on")
    window.window.setAppearance_(
        AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameAqua)
    )
    window.window.orderFrontRegardless()
    wait(0.8)
    # The app may capture its own windows without the screen recording permission.
    picture = Quartz.CGWindowListCreateImage(
        Quartz.CGRectNull,
        Quartz.kCGWindowListOptionIncludingWindow,
        window.window.windowNumber(),
        Quartz.kCGWindowImageBoundsIgnoreFraming,
    )
    save_png(AppKit.NSBitmapImageRep.alloc().initWithCGImage_(picture), "settings")
    window.window.orderOut_(None)


def draw_menu_bar() -> None:
    engine = SimpleNamespace(
        is_on=True, watching=True, paused=False, error=None, message="", preview=None
    )
    bar = menubar.MenuBar(engine, Settings())
    for name, change in (
        ("on", {}),
        ("action", {"message": "Next song"}),
        ("paused", {"message": "", "paused": True}),
        ("off", {"is_on": False, "paused": False}),
        ("problem", {"error": "Camera"}),
    ):
        vars(engine).update(change)
        bar.refresh()
        wait(0.3)
        button = bar.item.button()
        shot = snapshot(button)
        width, height = button.frame().size

        def draw():
            AppKit.NSColor.colorWithWhite_alpha_(0.2, 1).set()
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                ((0, 0), (width + 8, height + 4)), 6, 6
            ).fill()
            shot.drawInRect_(((4, 2), (width, height)))

        draw_image((round(width + 8), round(height + 4)), f"menubar-{name}", draw)
    AppKit.NSStatusBar.systemStatusBar().removeStatusItem_(bar.item)


def draw_gestures() -> None:
    for name in icons.TINTS:
        draw_image((64, 64), name, lambda: icons.tile(name, 64).drawInRect_(((0, 0), (64, 64))))
    picture(
        "see-circle", hand({"index": -4}),
        lambda frame, p: overlay.draw_spin(frame, p[8], 1, True), "Volume 54%",
    )
    side = hand({}, thumb=[(-0.3, -0.25), (-0.58, -0.42), (-0.88, -0.5), (-1.14, -0.54)])
    side[:, 0] *= -1
    picture(
        "see-flick", side, lambda frame, p: overlay.draw_flick(frame, p[4], 1), "Next song",
        center=(270, 300),
    )

    def arrows(frame, p):
        overlay.draw_flick(frame, p[8], 1)
        overlay.draw_flick(frame, p[8], -1)

    pinch = hand(
        {}, thumb=[(-0.27, -0.2), (-0.5, -0.46), (-0.66, -0.76), (-0.73, -1.05)],
        index=[(-0.42, -1.34), (-0.62, -1.32), (-0.74, -1.12)],
    )
    picture("see-pinch", pinch, arrows, "Next tab", center=(360, 330))
    snap = hand(
        {"index": -6}, thumb=[(-0.27, -0.2), (-0.46, -0.5), (-0.4, -0.86), (-0.24, -1.2)],
    )
    snap[9:13] = [(-0.05, -1.0), (0.02, -1.42), (-0.08, -1.5), (-0.17, -1.28)]
    picture(
        "see-snap", snap, lambda frame, p: overlay.draw_spin(frame, p[12], 1, True),
        "Switch app",
    )
    picture(
        "see-hold", hand({"index": -9, "middle": 0, "ring": 9}),
        lambda frame, p: overlay.draw_hold(frame, p, 0.7), "Claude",
    )


if __name__ == "__main__":
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    FOLDER.mkdir(exist_ok=True)
    draw_gestures()
    draw_menu_bar()
    draw_settings()
