"""
X11 has no equivalent of Windows' -transparentcolor, so the window is clipped
to the opaque pixels of the current frame with the X Shape extension.
"""
import ctypes
import tkinter as tk

from systems.platform.Linux.xlib import Xlib, Pixmap, Window, _load

ShapeBounding = 0
ShapeSet = 0

# Collect opacity inside Tcl: one call per frame instead of one per pixel.
_MASK_PROC = """
proc ::mikupet_opaque_rows {img} {
    set rows {}
    for {set y 0} {$y < [image height $img]} {incr y} {
        set row ""
        for {set x 0} {$x < [image width $img]} {incr x} {
            append row [expr {[$img transparency get $x $y] ? 0 : 1}]
        }
        lappend rows $row
    }
    return $rows
}
"""


def pack_mask(rows: list[str]) -> bytes:
    """Packs rows of '0'/'1' pixels into XBM data: LSB first, rows padded to whole bytes."""
    data = bytearray()
    for row in rows:
        data += int(row[::-1] or "0", 2).to_bytes((len(row) + 7) // 8, "little")
    return bytes(data)


class WindowShape:

    MAX_CACHED_MASKS = 256

    def __init__(self, root: tk.Tk):
        self.root = root
        self.xlib = Xlib.shared()

        self.xext = _load("Xext", "libXext.so.6")
        self.xext.XShapeCombineMask.argtypes = [ctypes.c_void_p, Window, ctypes.c_int, ctypes.c_int, ctypes.c_int, Pixmap, ctypes.c_int]

        self.root.tk.eval(_MASK_PROC)

        self.masks = {}
        self.applied = None
        self.window = None

    def apply(self, image: tk.PhotoImage):
        name = str(image)

        if name == self.applied:
            return

        window = self._window()
        if window is None:
            return

        mask = self.masks.get(name)
        if mask is None:
            mask = self.masks[name] = self._create_mask(image, window)

        self.xext.XShapeCombineMask(self.xlib.display, window, ShapeBounding, 0, 0, mask, ShapeSet)
        self.xlib.x11.XFlush(self.xlib.display)
        self.applied = name

    def destroy(self):
        """Free the cached masks; they live on the shared X connection, not in the window."""
        for pixmap in self.masks.values():
            self.xlib.x11.XFreePixmap(self.xlib.display, pixmap)
        self.masks.clear()
        self.applied = None

    def _window(self) -> int | None:
        # Shape Tk's wrapper window (the one the window manager sees), not the inner toplevel.
        # Tk only creates the wrapper when the window is first mapped.
        if self.window is None:
            if not self.root.winfo_ismapped():
                return None
            try:
                self.window = self.xlib.top_level(self.root.winfo_id())
            except tk.TclError:
                return None

        return self.window

    def _create_mask(self, image: tk.PhotoImage, window: int) -> int:
        if len(self.masks) >= self.MAX_CACHED_MASKS:
            for pixmap in self.masks.values():
                self.xlib.x11.XFreePixmap(self.xlib.display, pixmap)
            self.masks.clear()

        rows = self.root.tk.splitlist(self.root.tk.call("::mikupet_opaque_rows", str(image)))
        return self.xlib.x11.XCreateBitmapFromData(
            self.xlib.display, window, pack_mask(list(rows)), image.width(), image.height()
        )
