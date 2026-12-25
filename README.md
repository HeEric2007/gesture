# Gesture

Control macOS with webcam hand gestures. Everything runs locally.
Tracking runs at the webcam's own frame rate (30 FPS on the built-in camera).

## Status

Step 1 of 5: checking that Python can control macOS. There is no hand tracking yet.

    uv sync
    uv run python -m gesture.check

Keyboard and media keys need Accessibility permission for the app you run this
from (Terminal, VS Code, ...): System Settings > Privacy & Security > Accessibility.

## Planned gestures

| Gesture | Action |
|---|---|
| Point and circle your index finger clockwise / counterclockwise | Volume up / down |
| Fist with thumb out, flick right / left | Next / previous song |
| Index and middle fingers together, swipe right / left | Next / previous tab |
| Open palm, swipe right / left | Next / previous workspace |
| Three fingers up, hold | Open Claude in Google Chrome |
| Fist, hold | Play / pause |
| Peace sign (fingers spread), hold for 1 second | Pause / resume tracking |
