import unittest
from unittest import mock

import helpers  # noqa: F401  (adds source/ to sys.path)

from core.events.event_bus import EventBus
from core.events import event_types
from core.character import Character
from systems.platform.Linux import get_active_window as linux_window
from systems.platform.Linux.window_shape import pack_mask
from systems.window_system import WindowSystem


class PackMaskTest(unittest.TestCase):

    def test_bits_are_lsb_first_and_rows_padded(self):
        self.assertEqual(pack_mask(["10000000"]), b"\x01")
        self.assertEqual(pack_mask(["00000001"]), b"\x80")
        self.assertEqual(pack_mask(["1", "0"]), b"\x01\x00")
        self.assertEqual(pack_mask(["110000001"]), b"\x03\x01")

    def test_empty_row(self):
        self.assertEqual(pack_mask([""]), b"")


class WindowShapeDestroyTest(unittest.TestCase):

    def test_destroy_frees_cached_masks(self):
        from systems.platform.Linux.window_shape import WindowShape
        shape = WindowShape.__new__(WindowShape)
        shape.xlib = mock.Mock()
        shape.masks = {"a": 11, "b": 12}
        shape.applied = "a"
        shape.destroy()
        freed = [call.args[1] for call in shape.xlib.x11.XFreePixmap.call_args_list]
        self.assertEqual(sorted(freed), [11, 12])
        self.assertEqual(shape.masks, {})


class FakeXlib:
    root = 1

    def __init__(self, properties, geometry):
        self.properties = properties
        self._geometry = geometry

    def cardinals(self, window, name):
        return self.properties.get((window, name), [])

    def geometry(self, window):
        if window == self.root:
            return (0, 0, 1920, 1080)
        return self._geometry


class LinuxActiveWindowTest(unittest.TestCase):

    def rect(self, properties, geometry=(100, 200, 800, 600)):
        with mock.patch.object(linux_window, "_xlib", FakeXlib(properties, geometry)):
            return linux_window.get_active_window_rect(EventBus())

    def test_includes_wm_frame_like_windows(self):
        rect = self.rect({
            (1, "_NET_ACTIVE_WINDOW"): [42],
            (42, "_NET_FRAME_EXTENTS"): [2, 3, 30, 4],
            (42, "_NET_WM_PID"): [1234],
        })
        self.assertEqual(rect, (98, 170, 903, 804, 42, 1234))

    def test_excludes_client_side_shadows(self):
        rect = self.rect({
            (1, "_NET_ACTIVE_WINDOW"): [42],
            (42, "_GTK_FRAME_EXTENTS"): [10, 10, 5, 20],
        })
        self.assertEqual(rect, (110, 205, 890, 780, 42, 0))

    def test_no_active_window_falls_back_to_desktop(self):
        desktop = (0, 0, 1920, 1080, 1, 0)
        self.assertEqual(self.rect({}), desktop)
        self.assertEqual(self.rect({(1, "_NET_ACTIVE_WINDOW"): [0]}), desktop)

    def test_window_closed_while_reading(self):
        self.assertEqual(self.rect({(1, "_NET_ACTIVE_WINDOW"): [42]}, geometry=None), (0, 0, 1920, 1080, 1, 0))


class WindowSystemPlatformTest(unittest.TestCase):

    def window_system(self, os_name):
        bus = EventBus()
        with mock.patch("platform.system", return_value=os_name):
            return WindowSystem(bus=bus, pid=1)

    def test_linux_uses_x11_backend(self):
        self.assertIs(self.window_system("Linux").get_active_window_rect, linux_window.get_active_window_rect)

    def test_empty_active_window_is_ignored(self):
        system = self.window_system("Linux")
        updates = []
        system.bus.on(event_types.WINDOW_STATE_UPDATED, lambda event: updates.append(event.data))

        system.get_active_window_rect = lambda bus: (0, 0, 800, 600, 42, 99)
        system.check_window(None)
        system.get_active_window_rect = lambda bus: (0, 0, 0, 0, 0, 0)
        system.check_window(None)

        self.assertEqual(updates, [{"left": 0, "top": 0, "right": 800, "bottom": 600, "pid": 99}])

    def test_desktop_is_ignored_while_mikupet_has_focus(self):
        system = self.window_system("Linux")
        updates = []
        system.bus.on(event_types.WINDOW_STATE_UPDATED, lambda event: updates.append(event.data))
        focused = [True]
        system.app_has_focus = lambda: focused[0]

        system.get_active_window_rect = lambda bus: (0, 0, 800, 600, 42, 99)
        system.check_window(None)
        # Opening a character's menu: X11 reports the desktop (pid 0).
        system.get_active_window_rect = lambda bus: (0, 0, 1920, 1080, 1, 0)
        system.check_window(None)
        self.assertEqual(len(updates), 1)

        focused[0] = False
        system.check_window(None)
        self.assertEqual(updates[-1]["bottom"], 1080)

    def test_unsupported_platform_does_nothing(self):
        system = self.window_system("Darwin")
        self.assertIsNone(system.get_active_window_rect)
        system.check_window(None)


if __name__ == "__main__":
    unittest.main()
