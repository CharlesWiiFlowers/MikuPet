import ctypes
import tkinter as tk


def work_area(widget: tk.Misc, x: int, y: int) -> tuple[int, int, int, int]:
    """
    Returns (left, top, width, height) of the work area of the monitor containing
    the point (x, y). Outside Windows, falls back to the whole screen.
    """

    try:
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.restype = wintypes.HANDLE
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]

        MONITOR_DEFAULTTONEAREST = 2
        monitor = user32.MonitorFromPoint(wintypes.POINT(x, y), MONITOR_DEFAULTTONEAREST)

        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)

        if monitor and user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            rect = info.rcWork
            return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    except (AttributeError, OSError, ValueError):
        pass

    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()
