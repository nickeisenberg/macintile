"""The desktop picture of each display (`Screen(wallpaper=...)`).

macOS keeps one picture per display and Space: this sets the one of the
Space each display shows now.
"""

from __future__ import annotations

import logging

from AppKit import (
    NSURL,
    NSImageScaleAxesIndependently,
    NSImageScaleNone,
    NSImageScaleProportionallyUpOrDown,
    NSNumber,
    NSScreen,
    NSWorkspace,
    NSWorkspaceDesktopImageAllowClippingKey,
    NSWorkspaceDesktopImageScalingKey,
)

log = logging.getLogger(__name__)

# a mode: (scaling, clipping), as System Settings' Fill Screen, Fit to
# Screen, Stretch to Fill Screen and Center
MODES = {
    "fill": (NSImageScaleProportionallyUpOrDown, True),
    "fit": (NSImageScaleProportionallyUpOrDown, False),
    "stretch": (NSImageScaleAxesIndependently, False),
    "center": (NSImageScaleNone, False),
}


def set_wallpaper(screen: NSScreen, path: str, mode: str) -> None:
    """Show a picture on a display.

    Set each time: macOS reports the new picture only a moment later, so
    asking first could skip a change.

    Args:
        screen: The display.
        path: The picture.
        mode: How it fills the display: a `MODES` key.
    """
    workspace = NSWorkspace.sharedWorkspace()
    url = NSURL.fileURLWithPath_(path)
    scaling, clipping = MODES[mode]
    options = {
        NSWorkspaceDesktopImageScalingKey: NSNumber.numberWithInteger_(
            scaling
        ),
        NSWorkspaceDesktopImageAllowClippingKey: NSNumber.numberWithBool_(
            clipping
        ),
    }
    ok, error = workspace.setDesktopImageURL_forScreen_options_error_(
        url, screen, options, None
    )
    if not ok:
        log.error("could not set the wallpaper %s: %s", path, error)
