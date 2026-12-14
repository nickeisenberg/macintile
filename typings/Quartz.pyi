from collections.abc import Callable
from typing import Any

from CoreFoundation import CFMachPortRef, CFRunLoopSourceRef
from CoreFoundation import CFRunLoopAddSource as CFRunLoopAddSource
from CoreFoundation import CFRunLoopGetMain as CFRunLoopGetMain
from CoreFoundation import CFRunLoopRemoveSource as CFRunLoopRemoveSource
from CoreFoundation import kCFRunLoopCommonModes as kCFRunLoopCommonModes

class CGPoint:
    x: float
    y: float
    def __init__(self, x: float = ..., y: float = ...) -> None: ...

class CGSize:
    width: float
    height: float
    def __init__(self, width: float = ..., height: float = ...) -> None: ...

class CGEventRef: ...
class CGEventSourceRef: ...
class CGColorRef: ...

class CALayer:
    def setBorderWidth_(self, width: float) -> None: ...
    def setBorderColor_(self, color: CGColorRef) -> None: ...
    def setCornerRadius_(self, radius: float) -> None: ...
    def setCornerCurve_(self, curve: str) -> None: ...

kCACornerCurveContinuous: str

# Event types
kCGEventKeyDown: int
kCGEventLeftMouseDown: int
kCGEventLeftMouseUp: int
kCGEventMouseMoved: int
kCGEventRightMouseDown: int
kCGEventTapDisabledByTimeout: int
kCGEventTapDisabledByUserInput: int

# Event taps and posting
kCGSessionEventTap: int
kCGHIDEventTap: int
kCGHeadInsertEventTap: int
kCGEventTapOptionDefault: int

# Event fields, flags, buttons, sources
kCGKeyboardEventKeycode: int
kCGEventFlagMaskCommand: int
kCGMouseButtonLeft: int
kCGEventSourceStateHIDSystemState: int
kCGEventSourceStatePrivate: int

# Window lists
kCGNullWindowID: int
kCGWindowListOptionOnScreenOnly: int
kCGWindowListExcludeDesktopElements: int
kCGWindowListOptionIncludingWindow: int

# tap callback(proxy, type, event, refcon) -> the event, or None to drop it
CGEventTapCallBack = Callable[[Any, int, CGEventRef, Any], CGEventRef | None]

def CGEventTapCreate(
    tap: int,
    place: int,
    options: int,
    events_of_interest: int,
    callback: CGEventTapCallBack,
    user_info: Any,
) -> CFMachPortRef | None: ...
def CGEventTapEnable(tap: CFMachPortRef, enable: bool) -> None: ...
def CFMachPortCreateRunLoopSource(
    allocator: None, port: CFMachPortRef, order: int
) -> CFRunLoopSourceRef: ...
def CGEventCreate(source: CGEventSourceRef | None) -> CGEventRef: ...
def CGEventSourceButtonState(state: int, button: int) -> bool: ...
def CGEventCreateMouseEvent(
    source: CGEventSourceRef | None,
    mouse_type: int,
    position: CGPoint,
    button: int,
) -> CGEventRef: ...
def CGEventPost(tap: int, event: CGEventRef) -> None: ...
def CGEventGetFlags(event: CGEventRef) -> int: ...
def CGEventGetIntegerValueField(event: CGEventRef, field: int) -> int: ...
def CGEventGetLocation(event: CGEventRef) -> CGPoint: ...
def CGEventSourceCreate(state: int) -> CGEventSourceRef: ...
def CGEventSourceFlagsState(state: int) -> int: ...
def CGEventSourceSecondsSinceLastEventType(
    state: int, event_type: int
) -> float: ...
def CGWarpMouseCursorPosition(position: CGPoint) -> int: ...
def CGAssociateMouseAndMouseCursorPosition(connected: bool) -> int: ...
def CGWindowListCopyWindowInfo(
    option: int, relative_to: int
) -> list[dict[str, Any]] | None: ...
