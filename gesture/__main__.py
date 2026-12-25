"""Control macOS with hand gestures, from the menu bar."""

import argparse
import fcntl
import sys

from gesture import menubar, settings
from gesture.engine import Engine
from gesture.recording import Recorder

LOCK_PATH = settings.PATH.with_name("running.lock")


def lock(path=LOCK_PATH):
    """Return an open lock file, or None if Gesture is already running."""
    path.parent.mkdir(parents=True, exist_ok=True)
    file = path.open("w")
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        file.close()
        return None
    return file


def main() -> int:
    parser = argparse.ArgumentParser(prog="gesture", description=__doc__)
    parser.add_argument("--camera", type=int, default=0, help="camera number (default: 0)")
    parser.add_argument(
        "--record", action="store_true", help="save joint positions (never video) for tuning"
    )
    args = parser.parse_args()
    # Two copies would do everything twice. The lock lasts until this one quits.
    held = lock()
    if not held:
        print("Gesture is already running. Look for the hand in the menu bar.", file=sys.stderr)
        return 1
    recorder = Recorder() if args.record else None
    saved = settings.load()
    engine = Engine(saved, args.camera, recorder)

    def finish() -> None:
        if engine.error:
            print(engine.error, file=sys.stderr)
        if recorder and (path := recorder.save()):
            print(f"Saved joint positions to {path}")
        sys.stdout.flush()

    print("Gesture is in the menu bar. Click the hand icon to pause it or quit.")
    is_first_run = not settings.PATH.exists()
    if is_first_run:
        settings.save(saved)
    menubar.run(engine, saved, finish, is_first_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
