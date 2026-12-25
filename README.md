# Gesture

Control macOS with webcam hand gestures. Everything runs locally.
Tracking runs at the webcam's own frame rate (30 FPS on the built-in camera).

## Status

Step 3 of 5: hand tracking, volume, song skipping, and tab switching work. The
rest are next.

    uv sync
    uv run python -m gesture

This shows your webcam with the tracked hand drawn on it. Point your index finger and
circle it clockwise to raise the volume, or counterclockwise to lower it. The first
circle or so starts the gesture, then each full circle is 6%. The ring around your fingertip
appears when pointing is recognized, fills as you circle, and turns green once the
spin is controlling the volume.

To skip songs, make a fist with your thumb pointing right for the next song or left for
the previous one. When an arrow appears, flick your hand quickly the way it points.
Bringing your hand back does not count as another flick.

To switch tabs, hold up your index and middle fingers. When arrows appear on both sides,
swipe right for the next tab or left for the previous one. This works in whichever app is
in front, so click your browser first. Press q or Esc to quit.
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

## Planned gestures

| Gesture | Action |
|---|---|
| Point and circle your index finger clockwise / counterclockwise | Volume up / down |
| Fist with thumb pointing right / left, flick that way | Next / previous song |
| Index and middle fingers together, swipe right / left | Next / previous tab |
| Three fingers up, hold | Open Claude in Google Chrome |
| Fist, hold | Play / pause |
| Peace sign (fingers spread), hold for 1 second | Pause / resume tracking |
