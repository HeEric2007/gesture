"""Install Gesture as a Mac app: uv run python -m gesture.install"""

import argparse
import hashlib
import importlib.metadata
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy

from gesture import icons, settings
from gesture.login import BUNDLE_ID
from gesture.tracking import ensure_model

APP = Path("/Applications/Gesture.app")
RUNTIME = settings.PATH.with_name("runtime")  # where launcher.c looks for the code
HERE = Path(__file__).resolve().parent
LAUNCHER = HERE / "launcher.c"
INFO = {
    "CFBundleIdentifier": BUNDLE_ID,
    "CFBundleName": "Gesture",
    "CFBundleExecutable": "Gesture",
    "CFBundleIconFile": "Gesture",
    "CFBundlePackageType": "APPL",
    "CFBundleShortVersionString": "1.0",
    "CFBundleVersion": "1",
    "LSMinimumSystemVersion": "13.0",
    "LSUIElement": True,  # lives in the menu bar, not in the Dock
    "NSHighResolutionCapable": True,
    "NSCameraUsageDescription": (
        "Gesture watches your hand to control your Mac. Pictures never leave your Mac."
    ),
}


def _run(*command: str | Path) -> None:
    result = subprocess.run([str(part) for part in command], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed: {result.stderr.strip()}")


def _packages_version() -> str:
    packages = {f"{p.name}=={p.version}" for p in importlib.metadata.distributions()}
    return "\n".join([sys.version, *sorted(packages)])


def install_runtime(runtime: Path = RUNTIME) -> None:
    """Copy the code and the packages it needs, replacing any older copy."""
    model = ensure_model()
    fresh, old = runtime.with_name("runtime.new"), runtime.with_name("runtime.old")
    for leftover in (fresh, old):
        shutil.rmtree(leftover, ignore_errors=True)
    (fresh / "models").mkdir(parents=True)
    # Keep unchanged packages, since macOS scans new ones, which slows the next start.
    version = _packages_version()
    stamp = runtime / "packages.txt"
    keep = stamp.exists() and stamp.read_text() == version and (runtime / "packages").exists()
    # With -c the copies share disk space with the originals.
    if not keep:
        _run("/bin/cp", "-cR", Path(numpy.__file__).parent.parent, fresh / "packages")
    (fresh / "packages.txt").write_text(version)
    _run("/bin/cp", "-cR", HERE, fresh / "gesture")
    _run("/bin/cp", "-c", model, fresh / "models" / model.name)
    (fresh / "python").symlink_to(sys.base_prefix)
    if runtime.exists():
        runtime.rename(old)
        if keep:
            (old / "packages").rename(fresh / "packages")
    fresh.rename(runtime)
    shutil.rmtree(old, ignore_errors=True)


def build_app(app: Path) -> None:
    """Make the app itself, signed for this Mac only."""
    contents = app / "Contents"
    for folder in ("MacOS", "Resources"):
        (contents / folder).mkdir(parents=True)
    _run(
        "/usr/bin/clang", "-O2", "-Wall", "-Werror", "-mmacosx-version-min=13.0",
        "-framework", "CoreFoundation", LAUNCHER, "-o", contents / "MacOS" / "Gesture",
    )
    icons.save_app_icon(contents / "Resources" / "Gesture.icns")
    (contents / "Info.plist").write_bytes(plistlib.dumps(INFO | {"GestureBuild": _build()}))
    _run("/usr/bin/codesign", "--force", "--sign", "-", app)


def _build() -> str:
    """Changes only when the app itself has to be built again."""
    parts = LAUNCHER.read_bytes() + plistlib.dumps(INFO) + (HERE / "icons.py").read_bytes()
    return hashlib.sha256(parts).hexdigest()


def _installed_info(app: Path) -> dict:
    try:
        return plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    except (OSError, plistlib.InvalidFileException):
        return {}


def install_app(app: Path = APP) -> bool:
    """Install the app and return whether it changed, which resets its permissions."""
    info = _installed_info(app)
    if app.exists() and info.get("CFBundleIdentifier") != BUNDLE_ID:
        raise RuntimeError(f"{app} is a different app, so it was left alone.")
    if info.get("GestureBuild") == _build():
        return False
    with tempfile.TemporaryDirectory() as folder:
        fresh = Path(folder) / app.name
        build_app(fresh)
        if app.exists():
            shutil.rmtree(app)
        shutil.move(fresh, app)
    return True


def remove(app: Path = APP, runtime: Path = RUNTIME) -> None:
    if _installed_info(app).get("CFBundleIdentifier") == BUNDLE_ID:
        shutil.rmtree(app)
    shutil.rmtree(runtime, ignore_errors=True)


def main() -> int:
    from gesture.__main__ import lock

    parser = argparse.ArgumentParser(prog="gesture.install", description=__doc__)
    parser.add_argument("--remove", action="store_true", help="remove the app again")
    args = parser.parse_args()
    held = lock()
    if not held:
        print("Quit Gesture from its menu bar icon first, then try again.", file=sys.stderr)
        return 1
    try:
        if args.remove:
            remove()
            print("Removed Gesture. Your settings were kept.")
            return 0
        install_runtime()
        changed = install_app()
    except (RuntimeError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Installed {APP}. Open Gesture from Applications or Spotlight.")
    if changed:
        print("macOS will ask for the Camera and Accessibility permissions for Gesture itself.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
