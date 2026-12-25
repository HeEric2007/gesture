"""Draw a small hand in each gesture's shape."""

import math
import subprocess
import tempfile
from pathlib import Path

import AppKit

# Where each finger starts and which way it leans, on a 100 by 100 drawing.
_FINGERS = {"index": (35, 5), "middle": (47, 1), "ring": (59, -3), "little": (70, -8)}
_LENGTHS = {"index": 32, "middle": 36, "ring": 32, "little": 25}
_WIDTH = 10.5

_POSES = {  # fingers that are up, how far each leans, and the thumb's path
    "spin": ({"index": 0}, [(33, 34), (42, 42), (54, 42)]),
    "flick": ({}, [(42, 38), (28, 46), (12, 48)]),
    "pinch": ({"middle": -4, "ring": -8, "little": -15}, [(34, 30), (22, 42), (19, 56)]),
    "three": ({"index": 9, "middle": 0, "ring": -9}, [(33, 34), (44, 41), (60, 40)]),
    "fist": ({}, [(33, 34), (42, 42), (56, 42)]),
    "snap": ({"index": 14}, [(33, 34), (34, 50), (48, 63)]),
    "peace": ({"index": 15, "middle": -13}, [(33, 34), (44, 41), (60, 40)]),
}
_SHIFTS = {"flick": (6, 14), "fist": (-2, 14)}  # center the shapes without raised fingers
TINTS = {
    "spin": "systemBlueColor",
    "flick": "systemPinkColor",
    "pinch": "systemPurpleColor",
    "three": "systemOrangeColor",
    "fist": "systemGreenColor",
    "snap": "systemTealColor",
    "peace": "systemIndigoColor",
}


def _stroke(points: list[tuple[float, float]], width: float) -> None:
    path = AppKit.NSBezierPath.bezierPath()
    path.setLineWidth_(width)
    path.setLineCapStyle_(AppKit.NSLineCapStyleRound)
    path.setLineJoinStyle_(AppKit.NSLineJoinStyleRound)
    path.moveToPoint_(points[0])
    for point in points[1:]:
        path.lineToPoint_(point)
    path.stroke()


def _draw_hand(gesture: str, tint: AppKit.NSColor) -> None:
    up, thumb = _POSES[gesture]
    white = AppKit.NSColor.whiteColor()
    white.set()
    AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        ((29.5, 16), (46, 38)), 13, 13
    ).fill()
    for finger, (x, _) in _FINGERS.items():
        if finger in up:
            angle = math.radians(90 + up[finger])
            length = _LENGTHS[finger]
            tip = (x + length * math.cos(angle), 50 + length * math.sin(angle))
            _stroke([(x, 46), (x, 50), tip], _WIDTH)
        elif gesture != "pinch":
            _stroke([(x, 46), (x, 54)], _WIDTH)
    if gesture == "pinch":  # the index finger bends down to meet the thumb
        _stroke([(35, 48), (30, 66), (19, 62)], _WIDTH)
    if gesture == "snap":  # sparks where the finger slips off the thumb
        for degrees in (15, 50, 85):
            x, y = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            _stroke([(54 + 15 * x, 66 + 15 * y), (54 + 25 * x, 66 + 25 * y)], 5)
    # An outline in the tile's color separates the thumb from the palm.
    tint.set()
    _stroke(thumb, _WIDTH + 6)
    white.set()
    _stroke(thumb, _WIDTH)


def tile(gesture: str, size: float) -> AppKit.NSImage:
    """A rounded, colored tile with the hand shape in white."""

    def draw(_) -> bool:
        tint = getattr(AppKit.NSColor, TINTS[gesture])()
        tint.set()
        AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            ((0, 0), (size, size)), size * 0.24, size * 0.24
        ).fill()
        zoom = AppKit.NSAffineTransform.transform()
        zoom.scaleBy_(size / 100)
        zoom.translateXBy_yBy_(*_SHIFTS.get(gesture, (-2, 0)))
        zoom.concat()
        _draw_hand(gesture, tint)
        return True

    return AppKit.NSImage.imageWithSize_flipped_drawingHandler_((size, size), False, draw)


def _draw_app_icon(size: int) -> None:
    """A white hand on a blue square, with the margins macOS expects."""
    margin, side = size * 0.1, size * 0.8
    shape = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        ((margin, margin), (side, side)), side * 0.225, side * 0.225
    )
    light = AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.35, 0.68, 1.0, 1)
    dark = AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.05, 0.36, 0.93, 1)
    AppKit.NSGradient.alloc().initWithStartingColor_endingColor_(
        light, dark
    ).drawInBezierPath_angle_(shape, -90)
    style = AppKit.NSImageSymbolConfiguration.configurationWithPointSize_weight_(
        size * 0.46, AppKit.NSFontWeightMedium
    ).configurationByApplyingConfiguration_(
        AppKit.NSImageSymbolConfiguration.configurationWithPaletteColors_(
            [AppKit.NSColor.whiteColor()]
        )
    )
    hand = AppKit.NSImage.imageWithSystemSymbolName_accessibilityDescription_(
        "hand.raised.fill", None
    ).imageWithSymbolConfiguration_(style)
    width, height = hand.size()
    hand.drawInRect_((((size - width) / 2, (size - height) / 2), (width, height)))


def save_app_icon(path: Path) -> None:
    """Write the app icon in every size macOS uses."""
    with tempfile.TemporaryDirectory(suffix=".iconset") as folder:
        for points in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                size = points * scale
                bitmap = AppKit.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
                    None, size, size, 8, 4, True, False, AppKit.NSDeviceRGBColorSpace, 0, 0
                )
                AppKit.NSGraphicsContext.saveGraphicsState()
                AppKit.NSGraphicsContext.setCurrentContext_(
                    AppKit.NSGraphicsContext.graphicsContextWithBitmapImageRep_(bitmap)
                )
                _draw_app_icon(size)
                AppKit.NSGraphicsContext.restoreGraphicsState()
                name = f"icon_{points}x{points}{'@2x' if scale == 2 else ''}.png"
                data = bitmap.representationUsingType_properties_(
                    AppKit.NSBitmapImageFileTypePNG, {}
                )
                data.writeToFile_atomically_(str(Path(folder) / name), True)
        subprocess.run(["/usr/bin/iconutil", "-c", "icns", folder, "-o", str(path)], check=True)
