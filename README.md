# Gesture

Control macOS with webcam hand gestures. Everything runs locally.
Tracking runs at the webcam's own frame rate (30 FPS on the built-in camera).

## Status

All the gestures below work. Settings, custom gestures, and a menu bar icon are next.

    uv sync
    uv run python -m gesture

This shows your webcam with the tracked hand drawn on it. Point your index finger and
circle it clockwise to raise the volume, or counterclockwise to lower it. The first
circle or so starts the gesture, then each full circle is 8%. The ring around your fingertip
appears when pointing is recognized, fills as you circle, and turns green once the
spin is controlling the volume.

To skip songs, make a fist with your thumb pointing right for the next song or left for
the previous one. When an arrow appears, flick your hand quickly the way it points.
Bringing your hand back does not count as another flick.

To switch tabs, pinch your thumb and index finger together. When arrows appear on both
sides, drag right for the next tab or left for the previous one, then open your fingers.
Each pinch switches one tab. This works in whichever app is in front, so click your
browser first.

Holding a hand shape still fills a ring around your palm, and the action happens when the
ring is full. While paused, every gesture except the peace sign is ignored.

Press q or Esc in the video window to quit.
The first run downloads the hand tracking model (8 MB). After that no internet is
needed, and camera images never leave your Mac.

If a gesture is unreliable, add `--record` to save your hand's joint positions (never
video) to `recordings/`, which is not committed to Git.

To check that Python can control macOS:

    uv run python -m gesture.check

## Permissions

In System Settings > Privacy & Security, allow the app you run this from
(Terminal, VS Code, ...) under Camera, and under Accessibility for keyboard and
media keys. Quit and reopen that app afterwards.

## Gestures

| Gesture | Action |
|---|---|
| Point and circle your index finger clockwise / counterclockwise | Volume up / down |
| Fist with thumb pointing right / left, flick that way | Next / previous song |
| Pinch thumb and index finger, drag right / left | Next / previous tab |
| Three fingers up, hold | Open Claude in Google Chrome |
| Fist with thumb tucked in, hold | Play / pause |
| Peace sign (fingers spread), hold for 1 second | Pause / resume tracking |
