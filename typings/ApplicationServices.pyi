from collections.abc import Callable
from typing import Any

from CoreFoundation import CFRunLoopSourceRef

class AXUIElementRef: ...
class AXObserverRef: ...
class AXValueRef: ...

# Errors (AXError)
kAXErrorSuccess: int
kAXErrorNotificationAlreadyRegistered: int
kAXErrorCannotComplete: int

# Attributes
kAXChildrenAttribute: str
kAXCloseButtonAttribute: str
kAXFocusedApplicationAttribute: str
kAXFocusedWindowAttribute: str
kAXFrontmostAttribute: str
kAXHelpAttribute: str
kAXMainAttribute: str
kAXMinimizedAttribute: str
kAXPositionAttribute: str
kAXRoleAttribute: str
kAXSizeAttribute: str
kAXSubroleAttribute: str
kAXTitleAttribute: str
kAXWindowsAttribute: str

# Actions
kAXPressAction: str
kAXRaiseAction: str

# Notifications
kAXFocusedWindowChangedNotification: str
kAXUIElementDestroyedNotification: str
kAXWindowCreatedNotification: str
kAXWindowDeminiaturizedNotification: str
kAXWindowMiniaturizedNotification: str
kAXWindowMovedNotification: str
kAXWindowResizedNotification: str

# AXValue types
kAXValueCGPointType: int
kAXValueCGSizeType: int

kAXTrustedCheckOptionPrompt: str

def AXIsProcessTrusted() -> bool: ...
def AXIsProcessTrustedWithOptions(options: dict[str, Any] | None) -> bool: ...

# pyobjc returns output parameters: pass None, get (error, value) back.
def AXUIElementCreateApplication(pid: int) -> AXUIElementRef: ...
def AXUIElementCreateSystemWide() -> AXUIElementRef: ...
def AXUIElementCopyAttributeValue(
    element: AXUIElementRef, attribute: str, value: None
) -> tuple[int, Any]: ...
def AXUIElementSetAttributeValue(
    element: AXUIElementRef, attribute: str, value: Any
) -> int: ...
def AXUIElementIsAttributeSettable(
    element: AXUIElementRef, attribute: str, settable: None
) -> tuple[int, bool]: ...
def AXUIElementGetPid(
    element: AXUIElementRef, pid: None
) -> tuple[int, int]: ...
def AXUIElementPerformAction(element: AXUIElementRef, action: str) -> int: ...
def AXUIElementSetMessagingTimeout(
    element: AXUIElementRef, timeout: float
) -> int: ...
def AXValueCreate(value_type: int, value: Any) -> AXValueRef: ...
def AXValueGetValue(
    value: AXValueRef, value_type: int, out: None
) -> tuple[bool, Any]: ...

# callback(observer, element, notification, refcon)
AXObserverCallback = Callable[[AXObserverRef, AXUIElementRef, str, Any], None]

def AXObserverCreate(
    pid: int, callback: AXObserverCallback, observer: None
) -> tuple[int, AXObserverRef]: ...
def AXObserverAddNotification(
    observer: AXObserverRef,
    element: AXUIElementRef,
    notification: str,
    refcon: Any,
) -> int: ...
def AXObserverGetRunLoopSource(
    observer: AXObserverRef,
) -> CFRunLoopSourceRef: ...
