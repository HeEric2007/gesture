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


def draw_hand(frame: np.ndarray, hand: Hand) -> None:
    points = [tuple(map(int, point)) for point in hand.points[:, :2].round()]
    for start, end in BONES:
        cv2.line(frame, points[start], points[end], _BONE_COLOR, 2, cv2.LINE_AA)
    for point in points:
        cv2.circle(frame, point, 5, _JOINT_COLOR, -1, cv2.LINE_AA)


def draw_status(frame: np.ndarray, text: str) -> None:
    font, scale = cv2.FONT_HERSHEY_SIMPLEX, 0.7
    (width, height), _ = cv2.getTextSize(text, font, scale, 1)
    cv2.rectangle(frame, (12, 12), (width + 36, height + 36), (0, 0, 0), -1)
    cv2.putText(frame, text, (24, height + 23), font, scale, (255, 255, 255), 1, cv2.LINE_AA)
