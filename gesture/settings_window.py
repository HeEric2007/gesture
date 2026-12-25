"""The settings window. Changes apply at once, without a save button."""

from collections.abc import Callable
from dataclasses import replace

import AppKit

from gesture import icons, login, ui
from gesture.settings import CHOICES, RANGES, Settings, save

WIDTH = 500
MARGIN = 24
ROW_HEIGHT = 46
SAVE_DELAY = 0.4  # wait for a slider to settle before writing the file

GESTURES = {
    "spin": ("Circle", "Point and circle your index finger"),
    "flick": ("Thumb flick", "Fist with your thumb out, flick that way"),
    "pinch": ("Pinch and drag", "Pinch, drag sideways, then let go"),
    "three": ("Three fingers", "Hold up three fingers"),
    "fist": ("Fist", "Hold a fist with your thumb tucked in"),
    "snap": ("Snap", "Snap your fingers at the camera"),
    "peace": ("Peace sign", "Hold two fingers spread apart"),
}
SLIDERS = {
    "volume_per_circle": ("Volume speed", "Change per full circle", "{:.0%}"),
    "hold_seconds": ("Hold time", "How long to hold a hand shape", "{:.1f} s"),
}


class SettingsWindow:
    def __init__(
        self,
        settings: Settings,
        on_change: Callable[[Settings], None],
        on_power: Callable[[], None],
        on_camera: Callable[[], None],
        on_save: Callable[[Settings], None] = save,
    ) -> None:
        self.settings = settings
        self._on_change, self._on_save = on_change, on_save
        self._save_timer: AppKit.NSTimer | None = None
        self.popups: dict[str, AppKit.NSPopUpButton] = {}
        self.sliders: dict[str, AppKit.NSSlider] = {}
        self._values: dict[str, AppKit.NSTextField] = {}

        self.power = ui.Switch.alloc().init()
        ui.connect(self.power, lambda _: on_power())
        self.power.setAccessibilityLabel_("Gesture")
        self._status = _label("", 11, secondary=True)
        self._hand = _app_picture()
        self.messages = ui.Switch.alloc().init()
        self.messages.setAccessibilityLabel_("Show actions in the menu bar")
        ui.connect(self.messages, self._messages_changed)
        self.reset = _button("Restore Defaults", lambda _: self._change(Settings(), show=True))

        content = AppKit.NSStackView.stackViewWithViews_([
            _card([_row(self._hand, "Gesture", self._status, self.power)]),
            _heading("Gestures"),
            _card([self._gesture_row(name) for name in GESTURES]),
            _heading("Feel"),
            _card([self._slider_row(name) for name in SLIDERS] + [
                _row(None, "Show actions in the menu bar", "For example “Next song”", self.messages)
            ] + self._login_rows()),
            _footer(_button("Show Camera", lambda _: on_camera()), self.reset),
        ])
        content.setOrientation_(AppKit.NSUserInterfaceLayoutOrientationVertical)
        content.setAlignment_(AppKit.NSLayoutAttributeLeading)
        content.setSpacing_(8)
        content.setEdgeInsets_((12, MARGIN, MARGIN, MARGIN))
        views = content.arrangedSubviews()
        content.setCustomSpacing_afterView_(18, views[0])
        content.setCustomSpacing_afterView_(18, views[2])
        content.setCustomSpacing_afterView_(16, views[4])
        for view in views:
            view.widthAnchor().constraintEqualToConstant_(WIDTH - 2 * MARGIN).setActive_(True)

        style = (
            AppKit.NSWindowStyleMaskTitled
            | AppKit.NSWindowStyleMaskClosable
            | AppKit.NSWindowStyleMaskMiniaturizable
        )
        self.window = (
            AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0, 0), (WIDTH, 100)), style, AppKit.NSBackingStoreBuffered, False
            )
        )
        self.window.setTitle_("Gesture Settings")
        self.window.setTitlebarAppearsTransparent_(True)
        self.window.setReleasedWhenClosed_(False)
        self.window.setContentView_(content)
        self.window.setContentSize_(content.fittingSize())
        self.window.center()
        self._show_settings()

    def show(self) -> None:
        ui.bring_forward(self.window)

    def show_status(self, is_on: bool, text: str) -> None:
        """Match the main switch to whether gestures are running."""
        if bool(self.power.state()) != is_on:
            self.power.setState_(int(is_on))
        color = AppKit.NSColor.systemGreenColor() if is_on else AppKit.NSColor.tertiaryLabelColor()
        self._hand.setContentTintColor_(color)
        self._status.setStringValue_(text)
        self._status.setToolTip_(text)

    def _login_rows(self) -> list[AppKit.NSView]:
        if not login.is_app():
            return []
        self.login = ui.Switch.alloc().init()
        self.login.setAccessibilityLabel_("Open at login")
        self.login.setState_(int(login.opens_at_login()))
        ui.connect(self.login, self._login_changed)
        return [_row(None, "Open at login", "Start Gesture when you log in", self.login)]

    def _login_changed(self, switch: ui.Switch) -> None:
        problem = login.set_open_at_login(bool(switch.state()))
        switch.setState_(int(login.opens_at_login()))
        if problem:
            ui.explain("Could not change “Open at login”", problem)

    # --- Rows ---------------------------------------------------------------

    def _gesture_row(self, name: str) -> AppKit.NSView:
        title, detail = GESTURES[name]
        popup = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (0, 0)), False)
        popup.addItemsWithTitles_(list(CHOICES[name].values()))
        popup.widthAnchor().constraintEqualToConstant_(150).setActive_(True)
        popup.setAccessibilityLabel_(title)
        ui.connect(popup, lambda sender: self._choice_changed(name, sender))
        self.popups[name] = popup
        picture = AppKit.NSImageView.imageViewWithImage_(icons.tile(name, 32))
        return _row(picture, title, detail, popup)

    def _slider_row(self, name: str) -> AppKit.NSView:
        title, detail, _ = SLIDERS[name]
        low, high = RANGES[name]
        slider = AppKit.NSSlider.sliderWithValue_minValue_maxValue_target_action_(
            low, low, high, None, None
        )
        slider.setContinuous_(True)
        slider.widthAnchor().constraintEqualToConstant_(150).setActive_(True)
        slider.setAccessibilityLabel_(title)
        ui.connect(slider, lambda sender: self._slider_changed(name, sender))
        value = _label("", 12, secondary=True)
        # Digits of equal width keep the number from jittering while sliding.
        value.setFont_(AppKit.NSFont.monospacedDigitSystemFontOfSize_weight_(12, 0))
        value.setAlignment_(AppKit.NSTextAlignmentRight)
        value.widthAnchor().constraintEqualToConstant_(38).setActive_(True)
        self.sliders[name], self._values[name] = slider, value
        both = AppKit.NSStackView.stackViewWithViews_([slider, value])
        return _row(None, title, detail, both)

    # --- Changes ------------------------------------------------------------

    def _choice_changed(self, name: str, popup: AppKit.NSPopUpButton) -> None:
        self._change(replace(self.settings, **{name: list(CHOICES[name])[popup.indexOfSelectedItem()]}))

    def _slider_changed(self, name: str, slider: AppKit.NSSlider) -> None:
        digits = 2 if name == "volume_per_circle" else 1
        self._change(replace(self.settings, **{name: round(slider.doubleValue(), digits)}))

    def _messages_changed(self, switch: ui.Switch) -> None:
        self._change(replace(self.settings, show_messages=bool(switch.state())))

    def _change(self, settings: Settings, show: bool = False) -> None:
        if settings == self.settings:
            return
        self.settings = settings
        self._show_settings() if show else self._show_values()
        self._on_change(settings)
        if self._save_timer:
            self._save_timer.invalidate()
        self._save_timer = ui.once(SAVE_DELAY, lambda _: self.save_now())

    def save_now(self) -> None:
        """Write any change that is still waiting."""
        if self._save_timer:
            self._save_timer.invalidate()
            self._save_timer = None
            self._on_save(self.settings)

    def _show_settings(self) -> None:
        for name, popup in self.popups.items():
            popup.selectItemAtIndex_(list(CHOICES[name]).index(getattr(self.settings, name)))
        for name, slider in self.sliders.items():
            slider.setDoubleValue_(getattr(self.settings, name))
        self.messages.setState_(int(self.settings.show_messages))
        self._show_values()

    def _show_values(self) -> None:
        for name, label in self._values.items():
            label.setStringValue_(SLIDERS[name][2].format(getattr(self.settings, name)))
        self.reset.setEnabled_(self.settings != Settings())


# --- Building blocks --------------------------------------------------------


def _label(text: str, size: float, secondary: bool = False, weight=None) -> AppKit.NSTextField:
    label = AppKit.NSTextField.labelWithString_(text)
    label.setFont_(
        AppKit.NSFont.systemFontOfSize_weight_(size, weight or AppKit.NSFontWeightRegular)
    )
    label.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
    label.setContentCompressionResistancePriority_forOrientation_(490, 0)
    if secondary:
        label.setTextColor_(AppKit.NSColor.secondaryLabelColor())
    return label


def _heading(text: str) -> AppKit.NSView:
    label = _label(text, 13, weight=AppKit.NSFontWeightSemibold)
    row = AppKit.NSStackView.stackViewWithViews_([label])
    row.setEdgeInsets_((0, 10, 0, 0))
    return row


def _button(title: str, function: Callable) -> AppKit.NSButton:
    button = AppKit.NSButton.buttonWithTitle_target_action_(title, None, None)
    ui.connect(button, function)
    return button


def _spacer() -> AppKit.NSView:
    view = AppKit.NSView.alloc().init()
    view.setContentHuggingPriority_forOrientation_(1, 0)
    return view


def _app_picture() -> AppKit.NSImageView:
    view = AppKit.NSImageView.imageViewWithImage_(ui.symbol("hand.raised.fill", 24))
    view.widthAnchor().constraintEqualToConstant_(32).setActive_(True)
    return view


def _row(picture, title: str, detail, control: AppKit.NSView) -> AppKit.NSView:
    if isinstance(detail, str):
        detail = _label(detail, 11, secondary=True)
    text = AppKit.NSStackView.stackViewWithViews_([_label(title, 13), detail])
    text.setOrientation_(AppKit.NSUserInterfaceLayoutOrientationVertical)
    text.setAlignment_(AppKit.NSLayoutAttributeLeading)
    text.setSpacing_(1)
    row = AppKit.NSStackView.stackViewWithViews_([v for v in (picture, text, _spacer(), control) if v])
    row.setSpacing_(12)
    row.setEdgeInsets_((0, 12, 0, 12))
    row.heightAnchor().constraintEqualToConstant_(ROW_HEIGHT).setActive_(True)
    return row


def _footer(left: AppKit.NSView, right: AppKit.NSView) -> AppKit.NSView:
    return AppKit.NSStackView.stackViewWithViews_([left, _spacer(), right])


def _card(rows: list[AppKit.NSView]) -> AppKit.NSView:
    """Rows on a rounded background with thin lines between them."""
    views = []
    for row in rows:
        if views:
            line = AppKit.NSBox.alloc().init()
            line.setBoxType_(AppKit.NSBoxSeparator)
            views.append(line)
        views.append(row)
    stack = AppKit.NSStackView.stackViewWithViews_(views)
    stack.setOrientation_(AppKit.NSUserInterfaceLayoutOrientationVertical)
    stack.setSpacing_(0)
    background = AppKit.NSBox.alloc().init()
    background.setBoxType_(AppKit.NSBoxCustom)
    background.setTitlePosition_(AppKit.NSNoTitle)
    background.setCornerRadius_(10)
    background.setBorderWidth_(0)
    background.setFillColor_(AppKit.NSColor.quaternarySystemFillColor())
    card = AppKit.NSView.alloc().init()
    for view in (background, stack):
        view.setTranslatesAutoresizingMaskIntoConstraints_(False)
        card.addSubview_(view)
        for edge in ("topAnchor", "bottomAnchor", "leadingAnchor", "trailingAnchor"):
            getattr(view, edge)().constraintEqualToAnchor_(getattr(card, edge)()).setActive_(True)
    for view in views:
        inset = 0 if view in rows else 24
        view.widthAnchor().constraintEqualToAnchor_constant_(
            stack.widthAnchor(), -inset
        ).setActive_(True)
    return card
