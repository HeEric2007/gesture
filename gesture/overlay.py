"""Draw the tracked hand and status text on a camera frame."""

import cv2
import numpy as np

from gesture.tracking import Hand

# Joint numbers: 0 is the wrist, then four per finger from thumb to little finger.
BONES = [
    *[(0, 1), (1, 2), (2, 3), (3, 4)],
    *[(0, 5), (5, 6), (6, 7), (7, 8)],
    *[(5, 9), (9, 10), (10, 11), (11, 12)],
    *[(9, 13), (13, 14), (14, 15), (15, 16)],
    *[(13, 17), (0, 17), (17, 18), (18, 19), (19, 20)],
]
_BONE_COLOR = (235, 235, 235)
_JOINT_COLOR = (255, 140, 40)
_RING_COLOR = (150, 150, 150)
_PROGRESS_COLOR = (0, 200, 255)
_ACTIVE_COLOR = (90, 220, 60)


def draw_hand(frame: np.ndarray, hand: Hand) -> None:
    points = [tuple(map(int, point)) for point in hand.points[:, :2].round()]
    for start, end in BONES:
        cv2.line(frame, points[start], points[end], _BONE_COLOR, 2, cv2.LINE_AA)
    for point in points:
        cv2.circle(frame, point, 5, _JOINT_COLOR, -1, cv2.LINE_AA)


def draw_flick(frame: np.ndarray, tip: np.ndarray, side: int) -> None:
    """Show which way a thumb flick would count: 1 for right, -1 for left."""
    x, y = round(tip[0]), round(tip[1])
    start, end = (x + 30 * side, y), (x + 110 * side, y)
    cv2.arrowedLine(frame, start, end, _PROGRESS_COLOR, 8, cv2.LINE_AA, tipLength=0.4)


def draw_spin(frame: np.ndarray, tip: np.ndarray, progress: float, active: bool) -> None:
    """Ring the fingertip, filling in the direction of the spin until it starts."""
    center = (round(tip[0]), round(tip[1]))
    cv2.circle(frame, center, 38, _RING_COLOR, 3, cv2.LINE_AA)
    if active:
        cv2.circle(frame, center, 38, _ACTIVE_COLOR, 8, cv2.LINE_AA)
    elif progress:
        cv2.ellipse(
            frame, center, (38, 38), -90, 0, 360 * progress, _PROGRESS_COLOR, 8, cv2.LINE_AA
        )


def draw_hold(frame: np.ndarray, points: np.ndarray, progress: float) -> None:
    """Fill a ring around the palm while a hand shape is being held."""
    x, y = np.median(points[:, :2], axis=0).round().astype(int).tolist()
    cv2.circle(frame, (x, y), 60, _RING_COLOR, 3, cv2.LINE_AA)
    cv2.ellipse(
        frame, (x, y), (60, 60), -90, 0, 360 * progress, _PROGRESS_COLOR, 10, cv2.LINE_AA
    )


def draw_status(frame: np.ndarray, text: str) -> None:
    font, scale = cv2.FONT_HERSHEY_SIMPLEX, 0.7
    (width, height), _ = cv2.getTextSize(text, font, scale, 1)
    cv2.rectangle(frame, (12, 12), (width + 36, height + 36), (0, 0, 0), -1)
    cv2.putText(frame, text, (24, height + 23), font, scale, (255, 255, 255), 1, cv2.LINE_AA)


def draw_message(frame: np.ndarray, text: str) -> None:
    """Show what a gesture just did, centered near the bottom."""
    font, scale = cv2.FONT_HERSHEY_SIMPLEX, 1.4
    (width, height), _ = cv2.getTextSize(text, font, scale, 2)
    if width > frame.shape[1] - 80:  # shrink long error messages to fit
        scale *= (frame.shape[1] - 80) / width
        (width, height), _ = cv2.getTextSize(text, font, scale, 2)
    x, y = (frame.shape[1] - width) // 2, frame.shape[0] - 50
    cv2.rectangle(frame, (x - 24, y - height - 20), (x + width + 24, y + 24), (0, 0, 0), -1)
    cv2.putText(frame, text, (x, y), font, scale, (255, 255, 255), 2, cv2.LINE_AA)
