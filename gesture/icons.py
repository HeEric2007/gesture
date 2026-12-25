"""Draw a small hand in each gesture's shape."""

import math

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
    "peace": ({"index": 15, "middle": -13}, [(33, 34), (44, 41), (60, 40)]),
}
_SHIFTS = {"flick": (6, 14), "fist": (-2, 14)}  # center the shapes without raised fingers
TINTS = {
    "spin": "systemBlueColor",
    "flick": "systemPinkColor",
    "pinch": "systemPurpleColor",
    "three": "systemOrangeColor",
    "fist": "systemGreenColor",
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
