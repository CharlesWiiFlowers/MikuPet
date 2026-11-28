"""
PyInstaller runtime hook (added with --runtime-hook in build.ps1).

Custom runtime hooks run before PyInstaller's own Tcl/Tk hook, so an
incompletely extracted release shows a readable message instead of a
"Tk data directory not found" traceback.
"""

import fnmatch
import os
import sys


def missing_files(bundle_dir: str, app_dir: str) -> list[str]:
    missing = []

    try:
        names = os.listdir(bundle_dir)
    except OSError:
        names = []

    if not fnmatch.filter(names, "_tkinter*"):
        missing.append("_tkinter")

    # Tcl/Tk 8.x keeps its script libraries outside the DLLs.
    if fnmatch.filter(names, "tcl8*.dll"):
        for name in ("_tcl_data", "_tk_data"):
            if not os.path.isdir(os.path.join(bundle_dir, name)):
                missing.append(name)

    if not os.path.isdir(os.path.join(app_dir, "assets")):
        missing.append("assets")

    return missing


def _pyi_rthook():
    if not getattr(sys, "frozen", False):
        return

    missing = missing_files(sys._MEIPASS, os.path.dirname(sys.executable))

    if not missing:
        return

    from utils.crash_report import INSTALL_HINT, show_error

    show_error(f"{INSTALL_HINT}\n\nMissing: {', '.join(missing)}")
    sys.exit(1)


_pyi_rthook()
del _pyi_rthook
