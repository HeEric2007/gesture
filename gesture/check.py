"""Try each macOS action once and ask whether it worked."""

import subprocess
import sys
import time

from gesture import macos


def check_volume() -> None:
    start = macos.get_volume()
    target = start - 0.1 if start >= 0.5 else start + 0.1
    try:
        macos.set_volume(target)
        time.sleep(1)
        if abs(macos.get_volume() - target) > 0.04:
            raise macos.ActionError("The volume did not change.")
    finally:
        macos.set_volume(start)


def there_and_back(forward, back):
    def run() -> None:
        forward()
        time.sleep(1.5)
        back()

    return run


def switch_chrome_tabs() -> None:
    # Shortcuts go to the front window, which is the terminal until this runs.
    subprocess.run(["/usr/bin/open", "-a", "Google Chrome"], check=True)
    time.sleep(1.5)
    there_and_back(macos.next_tab, macos.previous_tab)()


# name, what to do first, what should happen, action
CHECKS = [
    (
        "Play/pause",
        "Start a song in Music or Spotify.",
        "the song pause, then resume",
        there_and_back(macos.play_pause, macos.play_pause),
    ),
    ("Next song", "Keep the song playing.", "the song skip", macos.next_song),
    (
        "Tabs",
        "Have two or more tabs open in Chrome. It will come to the front.",
        "the tab change, then change back",
        switch_chrome_tabs,
    ),
    (
        "Switch app",
        "Use another app for a moment, then come back here.",
        "that app come forward, then this one again",
        there_and_back(macos.switch_app, macos.switch_app),
    ),
    ("Open Claude", "Nothing to prepare.", "Claude open in Chrome", macos.open_claude),
]


def main() -> int:
    if not macos.can_send_keys():
        macos.request_key_access()
        print(
            "Sending keys is not allowed yet.\n"
            "1. Open System Settings > Privacy & Security > Accessibility.\n"
            "2. Turn on the app you are running this from (Terminal, VS Code, ...).\n"
            "3. Quit and reopen that app, then run this again."
        )
        return 1

    results = {}
    try:
        check_volume()
        results["Volume"] = "worked"
    except macos.ActionError as error:
        results["Volume"] = f"FAILED: {error}"
    print(f"Volume: {results['Volume']}")

    for name, prepare, expected, action in CHECKS:
        print(f"\n{name}: {prepare}")
        if input("Press Enter to test, or type s to skip: ").strip().lower() == "s":
            results[name] = "skipped"
            continue
        for seconds in range(4, 0, -1):
            print(f"  {seconds}...", flush=True)
            time.sleep(1)
        try:
            action()
        except macos.ActionError as error:
            results[name] = f"FAILED: {error}"
            print(f"  {error}")
            continue
        answer = input(f"Did you see {expected}? (y/n): ").strip().lower()
        results[name] = "worked" if answer.startswith("y") else "FAILED"

    print("\nResults")
    for name, result in results.items():
        print(f"  {name}: {result}")
    return int(any(result.startswith("FAILED") for result in results.values()))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        sys.exit(130)
