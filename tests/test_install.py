import plistlib
import subprocess

import pytest

from gesture import install, login
from gesture.settings_window import SettingsWindow


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    app = tmp_path_factory.mktemp("Applications") / "Gesture.app"
    assert install.install_app(app)
    return app


def test_the_app_is_complete_and_signed(app):
    info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
    assert info["LSUIElement"] and "hand" in info["NSCameraUsageDescription"]
    assert (app / "Contents" / "Resources" / "Gesture.icns").stat().st_size > 10_000
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", app], check=True)


def test_installing_again_keeps_the_app_and_its_permissions(app):
    before = (app / "Contents" / "MacOS" / "Gesture").stat().st_mtime_ns
    assert not install.install_app(app)
    assert (app / "Contents" / "MacOS" / "Gesture").stat().st_mtime_ns == before


def test_updating_replaces_the_code_but_keeps_unchanged_packages(tmp_path):
    runtime = tmp_path / "runtime"
    install.install_runtime(runtime)
    packages = (runtime / "packages").stat().st_ino
    (runtime / "gesture" / "leftover.py").touch()
    install.install_runtime(runtime)
    assert (runtime / "packages").stat().st_ino == packages
    assert not (runtime / "gesture" / "leftover.py").exists()
    assert (runtime / "python" / "lib" / "libpython3.12.dylib").exists()
    assert [file.name for file in tmp_path.iterdir()] == ["runtime"]

    (runtime / "packages.txt").write_text("older")
    install.install_runtime(runtime)
    assert (runtime / "packages").stat().st_ino != packages


def test_another_app_with_the_same_name_is_left_alone(tmp_path):
    other = tmp_path / "Gesture.app"
    (other / "Contents").mkdir(parents=True)
    (other / "Contents" / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "x"}))
    with pytest.raises(RuntimeError, match="different app"):
        install.install_app(other)
    install.remove(other, tmp_path / "runtime")
    assert other.exists()


def test_open_at_login_is_only_offered_in_the_app(monkeypatch):
    changes = []
    monkeypatch.setattr(login, "opens_at_login", lambda: bool(changes and changes[-1]))
    monkeypatch.setattr(login, "set_open_at_login", lambda wanted: changes.append(wanted))
    assert not hasattr(SettingsWindow(*make_arguments()), "login")
    monkeypatch.setattr(login, "is_app", lambda: True)
    window = SettingsWindow(*make_arguments())
    window.login.performClick_(None)
    assert changes == [True] and window.login.state()


def make_arguments():
    from gesture.settings import Settings

    return [Settings()] + [lambda *_: None] * 4
