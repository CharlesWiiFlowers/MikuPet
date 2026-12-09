"""
Get information about the active window on Linux (X11 or XWayland), using
the EWMH properties set by the window manager.
"""
from core.events.event_bus import EventBus
from core.events.event_types import EVENT_ERROR
from systems.platform.Linux.xlib import Xlib

_xlib = None
_failed = False

NO_WINDOW = (0, 0, 0, 0, 0, 0)


def _connection(bus: EventBus) -> Xlib | None:
    global _xlib, _failed

    if _xlib is None and not _failed:
        try:
            _xlib = Xlib.shared()
        except OSError as e:
            _failed = True
            bus.emit(EVENT_ERROR, data={"error": f"Failed to connect to X11: {e}"}, source=bus)

    return _xlib


def get_active_window_rect(bus: EventBus) -> tuple[int, int, int, int, int, int]:
    """Returns (left, top, right, bottom, window, pid) of the active window, like the Windows version."""
    xlib = _connection(bus)
    if xlib is None:
        return NO_WINDOW

    active = xlib.cardinals(xlib.root, "_NET_ACTIVE_WINDOW")

    # With no active window (e.g. the last one was closed), stand on the desktop, like Windows does.
    if not active or active[0] == 0:
        return _desktop(xlib)

    window = active[0]
    geometry = xlib.geometry(window)
    if geometry is None:
        return _desktop(xlib)

    x, y, width, height = geometry
    left, top, right, bottom = x, y, x + width, y + height

    # Include the WM decorations (like GetWindowRect)...
    frame = xlib.cardinals(window, "_NET_FRAME_EXTENTS")
    if len(frame) == 4:
        left, right, top, bottom = left - frame[0], right + frame[1], top - frame[2], bottom + frame[3]

    # ...but not the invisible shadows drawn by client-side decorated (GTK) apps.
    shadow = xlib.cardinals(window, "_GTK_FRAME_EXTENTS")
    if len(shadow) == 4:
        left, right, top, bottom = left + shadow[0], right - shadow[1], top + shadow[2], bottom - shadow[3]

    pid = (xlib.cardinals(window, "_NET_WM_PID") or [0])[0]

    return left, top, right, bottom, window, pid


def _desktop(xlib: Xlib) -> tuple[int, int, int, int, int, int]:
    geometry = xlib.geometry(xlib.root)
    if geometry is None:
        return NO_WINDOW

    x, y, width, height = geometry
    return x, y, x + width, y + height, xlib.root, 0
