# Gesture

Control macOS with webcam hand gestures. Everything runs locally.
Tracking runs at the webcam's own frame rate (30 FPS on the built-in camera).

## Status

Step 2 of 5: live hand tracking works. Gestures do not trigger actions yet.

    uv sync
    uv run python -m gesture

This shows your webcam with the tracked hand drawn on it. Press q or Esc to quit.
The first run downloads the hand tracking model (8 MB). After that no internet is
needed, and camera images never leave your Mac.

To check that Python can control macOS:

    uv run python -m gesture.check

## Permissions

In System Settings > Privacy & Security, allow the app you run this from
(Terminal, VS Code, ...) under Camera, and under Accessibility for keyboard and
media keys. Quit and reopen that app afterwards.

## Planned gestures

| Gesture | Action |
|---|---|
| Point and circle your index finger clockwise / counterclockwise | Volume up / down |
| Fist with thumb out, flick right / left | Next / previous song |
| Index and middle fingers together, swipe right / left | Next / previous tab |
| Three fingers up, hold | Open Claude in Google Chrome |
| Fist, hold | Play / pause |
| Peace sign (fingers spread), hold for 1 second | Pause / resume tracking |
