"""
Minimal ctypes bindings to Xlib, used on Linux (X11 or XWayland).

MikuPet opens its own display connection so it never interferes with Tk's.
"""

import ctypes
import ctypes.util

Window = ctypes.c_ulong
Atom = ctypes.c_ulong
Pixmap = ctypes.c_ulong

_ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


def _load(name: str, soname: str):
    return ctypes.cdll.LoadLibrary(ctypes.util.find_library(name) or soname)


class Xlib:
    """A display connection plus the Xlib calls MikuPet needs."""

    def __init__(self):
        x11 = self.x11 = _load("X11", "libX11.so.6")

        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XDefaultRootWindow.restype = Window
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        x11.XInternAtom.restype = Atom
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XGetWindowProperty.argtypes = [
            ctypes.c_void_p, Window, Atom, ctypes.c_long, ctypes.c_long, ctypes.c_int, Atom,
            ctypes.POINTER(Atom), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte)),
        ]
        x11.XFree.argtypes = [ctypes.c_void_p]
        x11.XGetGeometry.argtypes = [
            ctypes.c_void_p, Window, ctypes.POINTER(Window), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
        ]
        x11.XTranslateCoordinates.argtypes = [
            ctypes.c_void_p, Window, Window, ctypes.c_int, ctypes.c_int,
            ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.POINTER(Window),
        ]
        x11.XQueryTree.argtypes = [
            ctypes.c_void_p, Window, ctypes.POINTER(Window), ctypes.POINTER(Window),
            ctypes.POINTER(ctypes.POINTER(Window)), ctypes.POINTER(ctypes.c_uint),
        ]
        x11.XCreateBitmapFromData.restype = Pixmap
        x11.XCreateBitmapFromData.argtypes = [ctypes.c_void_p, Window, ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint]
        x11.XFreePixmap.argtypes = [ctypes.c_void_p, Pixmap]
        x11.XSetInputFocus.argtypes = [ctypes.c_void_p, Window, ctypes.c_int, ctypes.c_ulong]
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XSetErrorHandler.restype = ctypes.c_void_p
        x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]

        self.display = x11.XOpenDisplay(None)
        if not self.display:
            raise OSError("Cannot open the X display. MikuPet needs X11 or XWayland.")

        self.root = x11.XDefaultRootWindow(self.display)
        self._atoms = {}
        _install_error_handler(x11, self.display)

    _shared = None

    @classmethod
    def shared(cls) -> "Xlib":
        """The connection shared by MikuPet's X11 helpers. Raises OSError when X is unavailable."""
        if cls._shared is None:
            cls._shared = cls()
        return cls._shared

    def set_input_focus(self, window: int):
        RevertToParent = 2
        CurrentTime = 0
        self.x11.XSetInputFocus(self.display, window, RevertToParent, CurrentTime)
        self.x11.XFlush(self.display)

    def atom(self, name: str) -> int:
        if name not in self._atoms:
            self._atoms[name] = self.x11.XInternAtom(self.display, name.encode(), False)
        return self._atoms[name]

    def cardinals(self, window: int, name: str) -> list[int]:
        """Reads a 32-bit (CARDINAL/WINDOW) property; returns [] when it is missing."""
        actual_type = Atom()
        actual_format = ctypes.c_int()
        count = ctypes.c_ulong()
        remaining = ctypes.c_ulong()
        data = ctypes.POINTER(ctypes.c_ubyte)()

        AnyPropertyType = 0
        status = self.x11.XGetWindowProperty(
            self.display, window, self.atom(name), 0, 16, False, AnyPropertyType,
            ctypes.byref(actual_type), ctypes.byref(actual_format), ctypes.byref(count),
            ctypes.byref(remaining), ctypes.byref(data),
        )

        if status != 0 or not data:
            return []

        try:
            if actual_format.value != 32:
                return []
            # Format-32 properties are returned as C longs.
            values = ctypes.cast(data, ctypes.POINTER(ctypes.c_ulong))
            return [values[i] for i in range(count.value)]
        finally:
            self.x11.XFree(data)

    def top_level(self, window: int) -> int:
        """Returns the ancestor of a window that is a direct child of the root window."""
        while True:
            root, parent = Window(), Window()
            children = ctypes.POINTER(Window)()
            count = ctypes.c_uint()

            if not self.x11.XQueryTree(self.display, window, ctypes.byref(root), ctypes.byref(parent),
                                       ctypes.byref(children), ctypes.byref(count)):
                return window

            if children:
                self.x11.XFree(children)

            if parent.value in (0, root.value):
                return window

            window = parent.value

    def geometry(self, window: int) -> tuple[int, int, int, int] | None:
        """Returns (x, y, width, height) of a window in root coordinates."""
        root = Window()
        x, y = ctypes.c_int(), ctypes.c_int()
        width, height, border, depth = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()

        if not self.x11.XGetGeometry(self.display, window, ctypes.byref(root), ctypes.byref(x), ctypes.byref(y),
                                     ctypes.byref(width), ctypes.byref(height), ctypes.byref(border), ctypes.byref(depth)):
            return None

        child = Window()
        if not self.x11.XTranslateCoordinates(self.display, window, self.root, 0, 0,
                                              ctypes.byref(x), ctypes.byref(y), ctypes.byref(child)):
            return None

        return x.value, y.value, width.value, height.value


_previous_handler = None
_handler = None
_own_displays = set()


def _install_error_handler(x11, display):
    """
    The default Xlib error handler exits the process, and a window can vanish
    between two requests. Ignore errors on MikuPet's connections and pass the
    rest to the previous handler (Tk's).
    """
    global _previous_handler, _handler

    _own_displays.add(display)

    if _handler is not None:
        return

    def on_error(display, event):
        if display in _own_displays or not _previous_handler:
            return 0
        return _ERROR_HANDLER(_previous_handler)(display, event)

    _handler = _ERROR_HANDLER(on_error)
    _previous_handler = x11.XSetErrorHandler(ctypes.cast(_handler, ctypes.c_void_p))
