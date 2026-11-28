"""
Startup and crash reporting.

The executable is built with --windowed, so there is no console to show a
traceback. Startup and runtime errors are written to data/crash.log and
summarized in a message box instead.
"""

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sys
import traceback

from core.file_system import FileSystem


TITLE = "MikuPet"

INSTALL_HINT = (
    "MikuPet could not start because some of its files are missing or damaged.\n\n"
    "1. Extract the whole MikuPet.zip (right-click > Extract All) and run "
    "MikuPet.exe from the extracted folder, not from inside the zip.\n"
    "2. Keep MikuPet.exe next to its _internal and assets folders.\n"
    "3. If it still fails, check that your antivirus did not quarantine files "
    "and download a fresh copy from the official Releases page."
)

UNEXPECTED_ERROR = "MikuPet stopped because of an unexpected error."

_INSTALL_MARKERS = ("_tk_data", "_tcl_data", "init.tcl", "tk.tcl", "tk data directory", "tcl data directory")


def is_install_error(exc: BaseException) -> bool:
    """True when the error means the Tcl/Tk files bundled with MikuPet are missing."""
    if isinstance(exc, ImportError):
        name = exc.name or ""
        return "tkinter" in name or "tkinter" in str(exc)

    if type(exc).__name__ == "TclError" or isinstance(exc, FileNotFoundError):
        text = str(exc).lower()
        return any(marker in text for marker in _INSTALL_MARKERS)

    return False


def write_crash_log(text: str) -> Path | None:
    try:
        path = FileSystem.data("crash.log")
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat(timespec='seconds')}]\n{text}\n")

        return path
    except OSError:
        return None


def show_error(message: str):
    # sys.stderr is None in --windowed executables.
    if sys.stderr is not None:
        print(message, file=sys.stderr)

    try:
        import ctypes
        MB_ICONERROR = 0x10
        ctypes.windll.user32.MessageBoxW(None, message, TITLE, MB_ICONERROR)
    except (AttributeError, OSError):
        pass


def report(exc: BaseException):
    log = write_crash_log("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))

    message = INSTALL_HINT if is_install_error(exc) else UNEXPECTED_ERROR

    if log is not None:
        message += f"\n\nDetails were saved to:\n{log}"

    show_error(message)


_reported_callback_errors = set()


def report_callback_error(exc_type, exc, tb):
    """Tk swallows errors raised in widget callbacks; report each distinct one once."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))

    if text in _reported_callback_errors:
        return

    _reported_callback_errors.add(text)
    report(exc)


def install_tk_handler():
    import tkinter

    tkinter.Tk.report_callback_exception = lambda root, exc_type, exc, tb: report_callback_error(exc_type, exc, tb)


@contextmanager
def guard():
    """Report any error raised inside the block and exit cleanly."""
    try:
        yield
    except Exception as exc:
        report(exc)
        sys.exit(1)
