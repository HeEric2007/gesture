"""The menu bar icon and its menu."""

import signal

import AppKit

from gesture import macos, ui
from gesture.engine import Engine
from gesture.preview import PreviewWindow
from gesture.settings import Settings
from gesture.settings_window import SettingsWindow

# Filled hand and green dot: on. Outlined hand and orange dot: paused. Crossed out: off.
LOOKS = {
    "on": ("hand.raised.fill", "systemGreenColor", "Gesture is on"),
    "starting": ("hand.raised.fill", "systemGrayColor", "Starting the camera…"),
    "paused": ("hand.raised", "systemOrangeColor", "Paused: hold a peace sign to resume"),
    "off": ("hand.raised.slash", None, "Gesture is off"),
    "error": ("hand.raised.slash", "systemRedColor", "Gesture stopped"),
}
KEYBOARD_SETTINGS = (
    "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
)


def state(engine: Engine) -> str:
    if engine.is_on:
        if engine.paused:
            return "paused"
        return "on" if engine.watching else "starting"
    return "error" if engine.error else "off"


class MenuBar:
    def __init__(self, engine: Engine, settings: Settings) -> None:
        self._engine = engine
        self._settings = settings
        self._look = None
        self.preview = PreviewWindow(engine)
        self.window = SettingsWindow(settings, self._change_settings, self.toggle, self.preview.show)
        self.item = AppKit.NSStatusBar.systemStatusBar().statusItemWithLength_(
            AppKit.NSVariableStatusItemLength
        )
        self.item.button().setImagePosition_(AppKit.NSImageLeading)
        self.menu = AppKit.NSMenu.alloc().init()
        self.menu.setAutoenablesItems_(False)
        self._status = self._add("")
        self._status.setEnabled_(False)
        self._reason = self._add("What Happened…", lambda _: self._explain())
        self._keyboard = self._add("Allow Song and Tab Control…", self._allow_keyboard)
        self.menu.addItem_(AppKit.NSMenuItem.separatorItem())
        self._power = self._add("Turn Off", lambda _: self.toggle())
        self._pause = self._add("Pause", self._toggle_pause)
        self.menu.addItem_(AppKit.NSMenuItem.separatorItem())
        self._add("Settings…", lambda _: self.window.show(), ",")
        self._add("Show Camera", lambda _: self.preview.show())
        self.menu.addItem_(AppKit.NSMenuItem.separatorItem())
        self._add("Quit Gesture", lambda _: AppKit.NSApp.terminate_(None), "q")
        self.item.setMenu_(self.menu)
        self.refresh()

    def _add(self, title: str, function=None, key: str = "") -> AppKit.NSMenuItem:
        item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, None, key)
        if function:
            ui.connect(item, function)
        self.menu.addItem_(item)
        return item

    def toggle(self) -> None:
        if self._engine.is_on:
            self._engine.stop(wait=False)  # so the interface stays smooth
        else:
            self._engine.start()
        self._look = None  # correct the switch if it could not start
        self.refresh()

    def _change_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._engine.apply(settings)

    def _toggle_pause(self, _) -> None:
        self._engine.set_paused(not self._engine.paused)

    def _explain(self) -> None:
        ui.explain("Gesture stopped", self._engine.error or "")

    def _allow_keyboard(self, _) -> None:
        macos.request_key_access()
        AppKit.NSWorkspace.sharedWorkspace().openURL_(
            AppKit.NSURL.URLWithString_(KEYBOARD_SETTINGS)
        )

    def refresh(self) -> None:
        """Match the icon and menu to what the engine is doing."""
        now = state(self._engine)
        message = self._engine.message if self._settings.show_messages else ""
        look = (now, message, self._engine.error, macos.can_send_keys())
        if look == self._look:
            return
        self._look = look
        name, color, text = LOOKS[now]
        button = self.item.button()
        button.setImage_(ui.symbol(name, 14, text))
        button.setAppearsDisabled_(now == "off")
        button.setAttributedTitle_(_title(color, message))
        button.setToolTip_(self._engine.error if now == "error" else text)

        running = now not in ("off", "error")
        self._status.setTitle_(text)
        self._reason.setHidden_(now != "error")
        self._power.setTitle_("Turn Off" if running else "Turn On")
        self._pause.setTitle_("Resume" if now == "paused" else "Pause")
        self._pause.setEnabled_(running)
        self._keyboard.setHidden_(macos.can_send_keys())
        self.window.show_status(running, self._engine.error or text)


def _title(color: str | None, message: str) -> AppKit.NSAttributedString:
    """A colored dot, followed by what a gesture just did."""
    title = AppKit.NSMutableAttributedString.alloc().init()

    def add(text: str, attributes: dict) -> None:
        part = AppKit.NSAttributedString.alloc().initWithString_attributes_(text, attributes)
        title.appendAttributedString_(part)

    if color:
        add(" ●", {
            AppKit.NSForegroundColorAttributeName: getattr(AppKit.NSColor, color)(),
            AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(8),
            AppKit.NSBaselineOffsetAttributeName: 2,
        })
    if message:
        if len(message) > 40:
            message = message[:39] + "…"
        add(f" {message}", {AppKit.NSFontAttributeName: AppKit.NSFont.menuBarFontOfSize_(0)})
    return title


class AppDelegate(AppKit.NSObject):
    """Starts and stops everything together with the app."""

    def applicationDidFinishLaunching_(self, _):
        self.menubar = MenuBar(self.engine, self.settings)
        self.engine.start()
        self.timers = [
            ui.repeat(0.1, lambda _: self.menubar.refresh()),
            ui.repeat(1 / 30, lambda _: self.menubar.preview.refresh()),
        ]
        center = AppKit.NSWorkspace.sharedWorkspace().notificationCenter()
        for name, selector in (
            (AppKit.NSWorkspaceWillSleepNotification, "macWillSleep:"),
            (AppKit.NSWorkspaceDidWakeNotification, "macDidWake:"),
        ):
            center.addObserver_selector_name_object_(self, selector, name, None)
        if not macos.can_send_keys():
            macos.request_key_access()
        if self.is_first_run:
            self.menubar.window.show()

    def applicationShouldHandleReopen_hasVisibleWindows_(self, _, has_windows):
        """Opening the app again shows the settings, since it has no Dock icon."""
        self.menubar.window.show()
        return False

    def macWillSleep_(self, _):
        self.was_on = self.engine.is_on
        self.engine.stop()

    def macDidWake_(self, _):
        if getattr(self, "was_on", False):
            self.engine.start()

    def applicationWillTerminate_(self, _):
        self.engine.stop()
        self.menubar.window.save_now()
        self.finish()


def run(engine: Engine, settings: Settings, finish, is_first_run: bool = False) -> None:
    """Show the menu bar icon until the user quits, then call finish()."""
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    app.setMainMenu_(_main_menu())
    delegate = AppDelegate.alloc().init()
    delegate.engine, delegate.settings, delegate.finish = engine, settings, finish
    delegate.is_first_run = is_first_run
    app.setDelegate_(delegate)
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, lambda *_: app.terminate_(None))
    app.run()


def _main_menu() -> AppKit.NSMenu:
    """Gives windows the usual Command-W and Command-Q shortcuts."""
    menu, holder = AppKit.NSMenu.alloc().init(), AppKit.NSMenuItem.alloc().init()
    window = AppKit.NSMenu.alloc().init()
    window.addItemWithTitle_action_keyEquivalent_("Close Window", "performClose:", "w")
    window.addItemWithTitle_action_keyEquivalent_("Quit Gesture", "terminate:", "q")
    holder.setSubmenu_(window)
    menu.addItem_(holder)
    return menu
