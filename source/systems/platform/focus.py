import tkinter as tk


def force_focus(widget: tk.Misc):
    """
    Gives keyboard focus to a borderless (override-redirect) window.

    On X11, Tk's focus_force only updates Tk's own focus state: the window never
    gets X focus, so it never receives <FocusOut> when the user clicks elsewhere.
    """
    widget.focus_force()

    if widget.tk.call("tk", "windowingsystem") != "x11":
        return

    try:
        from systems.platform.Linux.xlib import Xlib

        xlib = Xlib.shared()
        xlib.set_input_focus(xlib.top_level(widget.winfo_toplevel().winfo_id()))
    except (OSError, tk.TclError):
        pass
