"""Pictures for the bar: an ``Icon`` (``macintile.widget.base``) loaded
as an NSImage once, then kept, and drawn into a square on a flipped view.

An image that can't be loaded (no such file, no such app or symbol) is
logged once and drawn as nothing; its room in the bar stays. ``clear``
forgets them all (a config reload), so a changed or new file is read
again.
"""

from __future__ import annotations

import logging
import os
from collections import OrderedDict
from typing import Any

from AppKit import (
    NSCompositingOperationSourceOver,
    NSGraphicsContext,
    NSImage,
    NSImageInterpolationNone,
    NSImageSymbolConfiguration,
    NSMakeRect,
    NSWorkspace,
    NSZeroRect,
)

from macintile.native.canvas import colour
from macintile.widget.base import Icon

log = logging.getLogger(__name__)

_images: dict[Icon, Any] = {}
# the icons of what menus list (files, apps): many, and changing, so
# only the LISTED_KEPT used last are kept
LISTED = ("path", "app")
LISTED_KEPT = 500
_listed: OrderedDict[Icon, Any] = OrderedDict()


def _app_path(value: str) -> str | None:
    """An app's bundle path from its .app path, name or bundle id."""
    if value.endswith(".app") or "/" in value:
        path = os.path.expanduser(value)
        return path if os.path.exists(path) else None
    ws = NSWorkspace.sharedWorkspace()
    path = ws.fullPathForApplication_(value)
    if path:
        return str(path)
    url = ws.URLForApplicationWithBundleIdentifier_(value)
    if url is not None:
        return str(url.path())
    return None


def _load(icon: Icon) -> Any:
    if icon.kind == "file":
        return NSImage.alloc().initWithContentsOfFile_(icon.value)
    if icon.kind == "app":
        path = _app_path(icon.value)
        if path is None:
            return None
        return NSWorkspace.sharedWorkspace().iconForFile_(path)
    if icon.kind == "path":
        path = os.path.expanduser(icon.value)
        if not os.path.exists(path):
            return None
        return NSWorkspace.sharedWorkspace().iconForFile_(path)
    if icon.kind == "symbol":
        image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
            icon.value, None
        )
        if image is None:
            return None
        config = NSImageSymbolConfiguration.configurationWithPointSize_weight_(
            icon.size, 0.0
        )
        if icon.color is not None:
            config = config.configurationByApplyingConfiguration_(
                NSImageSymbolConfiguration.configurationWithHierarchicalColor_(
                    colour(icon.color)
                )
            )
        return image.imageWithSymbolConfiguration_(config)
    return None


def clear() -> None:
    """Forget every loaded image, and every one that failed."""
    _images.clear()
    _listed.clear()


def image(icon: Icon) -> Any:
    """``icon`` as an NSImage, None if it can't be loaded."""
    icon = icon._replace(alpha=1.0)  # one image, however faded
    kept = _listed if icon.kind in LISTED else _images
    if icon in kept:
        if kept is _listed:
            _listed.move_to_end(icon)  # used lately: kept longest
        return kept[icon]
    try:
        found = _load(icon)
    except Exception:
        log.exception("could not load %s %r", icon.kind, icon.value)
        found = None
    if found is None and icon.kind == "path":
        # a file listed in a menu that is gone: it may come back
        log.debug("no file %r for its icon", icon.value)
        return None
    if found is None:
        log.warning("bar: no %s %r to draw", icon.kind, icon.value)
    kept[icon] = found
    if kept is _listed and len(_listed) > LISTED_KEPT:
        _listed.popitem(last=False)  # the one unused longest
    return found


def draw(icon: Icon, x: float, y: float) -> None:
    """Draw ``icon`` in the ``icon.size`` square at ``x``, ``y`` (its top
    left, on a flipped view), keeping the picture's shape."""
    found = image(icon)
    if found is None:
        return
    s = found.size()
    side = icon.size
    w, h = side, side
    if s.width > 0 and s.height > 0:  # fit, centred, aspect kept
        scale = min(side / s.width, side / s.height)
        w, h = s.width * scale, s.height * scale
    context = NSGraphicsContext.currentContext() if icon.pixelated else None
    before = 0
    if context is not None:  # pixel art: no smoothing. Not part of the
        # graphics state (restoreGraphicsState leaves it): set back by hand
        before = context.imageInterpolation()
        context.setImageInterpolation_(NSImageInterpolationNone)
    try:
        found.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
            NSMakeRect(x + (side - w) / 2, y + (side - h) / 2, w, h),
            NSZeroRect,
            NSCompositingOperationSourceOver,
            icon.alpha,
            True,
            None,
        )
    finally:
        if context is not None:
            context.setImageInterpolation_(before)
