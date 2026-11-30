import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import REPO_ROOT, TempRootTestCase

from utils import crash_report


def load_hook():
    spec = importlib.util.spec_from_file_location("pyi_rth_install_check", REPO_ROOT / "scripts/pyi_rth_install_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class InstallCheckHookTest(unittest.TestCase):

    def setUp(self):
        self.hook = load_hook()
        self.app = Path(tempfile.mkdtemp())
        self.bundle = self.app / "_internal"
        self.bundle.mkdir()

        (self.app / "assets").mkdir()
        (self.bundle / "_tkinter.pyd").touch()
        (self.bundle / "tcl86t.dll").touch()
        (self.bundle / "_tcl_data").mkdir()
        (self.bundle / "_tk_data").mkdir()

    def missing(self):
        return self.hook.missing_files(str(self.bundle), str(self.app))

    def test_complete_release(self):
        self.assertEqual(self.missing(), [])

    def test_partial_extraction_is_detected(self):
        (self.bundle / "_tk_data").rmdir()
        (self.bundle / "_tkinter.pyd").unlink()
        (self.app / "assets").rmdir()

        self.assertEqual(self.missing(), ["_tkinter", "_tk_data", "assets"])

    def test_folder_name_with_wildcard_characters(self):
        bracketed = self.app.parent / f"{self.app.name} [1.2.0]"
        self.app.rename(bracketed)
        self.app, self.bundle = bracketed, bracketed / "_internal"

        self.assertEqual(self.missing(), [])

    def test_tcl_dirs_only_required_for_tcl8(self):
        (self.bundle / "tcl86t.dll").unlink()
        (self.bundle / "_tcl_data").rmdir()
        (self.bundle / "_tk_data").rmdir()

        self.assertEqual(self.missing(), [])

    def test_hook_does_nothing_from_source(self):
        with mock.patch.object(crash_report, "show_error") as show_error:
            load_hook()
        show_error.assert_not_called()


class CrashReportTest(TempRootTestCase):

    def raise_and_report(self, exc):
        with mock.patch.object(crash_report, "show_error") as show_error:
            with self.assertRaises(SystemExit) as ctx:
                with crash_report.guard():
                    raise exc
        self.assertEqual(ctx.exception.code, 1)
        return show_error

    def test_install_errors_are_recognized(self):
        tcl_error = type("TclError", (Exception,), {})

        self.assertTrue(crash_report.is_install_error(ModuleNotFoundError("No module named '_tkinter'", name="_tkinter")))
        self.assertTrue(crash_report.is_install_error(FileNotFoundError('Tk data directory "C:\\\\MikuPet\\\\_internal\\\\_tk_data" not found.')))
        self.assertTrue(crash_report.is_install_error(tcl_error("Can't find a usable init.tcl in the following directories")))
        self.assertFalse(crash_report.is_install_error(tcl_error('bad window path name ".!toplevel"')))
        self.assertFalse(crash_report.is_install_error(ModuleNotFoundError("No module named 'foo'", name="foo")))
        self.assertFalse(crash_report.is_install_error(ValueError("boom")))

    def test_install_error_shows_hint_and_logs_traceback(self):
        show_error = self.raise_and_report(ModuleNotFoundError("No module named '_tkinter'", name="_tkinter"))

        message = show_error.call_args.args[0]
        self.assertTrue(message.startswith(crash_report.INSTALL_HINT))
        self.assertIn("crash.log", message)

        log = (self.tmp / "data/crash.log").read_text(encoding="utf-8")
        self.assertIn("ModuleNotFoundError", log)
        self.assertIn("Traceback", log)

    def test_unexpected_error_is_logged(self):
        show_error = self.raise_and_report(ValueError("boom"))

        self.assertTrue(show_error.call_args.args[0].startswith(crash_report.UNEXPECTED_ERROR))
        self.assertIn("ValueError: boom", (self.tmp / "data/crash.log").read_text(encoding="utf-8"))

    def test_tk_callback_errors_are_reported_once(self):
        crash_report._reported_callback_errors.clear()

        def fail():
            raise ValueError("bad sprite")

        with mock.patch.object(crash_report, "show_error") as show_error:
            for _ in range(3):
                try:
                    fail()
                except ValueError as e:
                    crash_report.report_callback_error(type(e), e, e.__traceback__)

        show_error.assert_called_once()
        self.assertEqual((self.tmp / "data/crash.log").read_text(encoding="utf-8").count("ValueError: bad sprite"), 1)

    def test_tk_handler_is_installed(self):
        import tkinter

        original = tkinter.Tk.report_callback_exception
        self.addCleanup(setattr, tkinter.Tk, "report_callback_exception", original)

        crash_report.install_tk_handler()

        with mock.patch.object(crash_report, "report_callback_error") as handler:
            tkinter.Tk.report_callback_exception(None, ValueError, ValueError("x"), None)
        handler.assert_called_once()

    def test_keyboard_interrupt_is_not_reported(self):
        with mock.patch.object(crash_report, "show_error") as show_error:
            with self.assertRaises(KeyboardInterrupt):
                with crash_report.guard():
                    raise KeyboardInterrupt()

        show_error.assert_not_called()
        self.assertFalse((self.tmp / "data/crash.log").exists())

if __name__ == "__main__":
    unittest.main()
