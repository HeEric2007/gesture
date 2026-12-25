"""Whether Gesture runs as an app, and whether it opens at login."""

import AppKit
import objc

BUNDLE_ID = "io.github.heeric2007.gesture"
_ENABLED, _NEEDS_APPROVAL = 1, 2  # SMAppServiceStatus

for _name in (b"registerAndReturnError:", b"unregisterAndReturnError:"):
    objc.registerMetaDataForSelector(
        b"SMAppService",
        _name,
        {"retval": {"type": b"Z"}, "arguments": {2: {"type_modifier": b"o"}}},
    )


def is_app() -> bool:
    return AppKit.NSBundle.mainBundle().bundleIdentifier() == BUNDLE_ID


def _service():
    objc.loadBundle(
        "ServiceManagement",
        {},
        "/System/Library/Frameworks/ServiceManagement.framework",
        scan_classes=False,
    )
    return objc.lookUpClass("SMAppService").mainAppService()


def opens_at_login() -> bool:
    return _service().status() == _ENABLED


def set_open_at_login(wanted: bool) -> str | None:
    """Change it, and return what went wrong if it did not work."""
    service = _service()
    if wanted:
        done, error = service.registerAndReturnError_(None)
    else:
        done, error = service.unregisterAndReturnError_(None)
    if wanted and service.status() == _NEEDS_APPROVAL:
        return "Allow Gesture in System Settings > General > Login Items & Extensions."
    return None if done else str(error.localizedDescription() if error else "Unknown error")
