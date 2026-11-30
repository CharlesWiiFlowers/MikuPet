import json
import os
import shutil
import unittest

from helpers import TempRootTestCase

try:
    import tkinter as tk
    _root = tk.Tk()
    _root.withdraw()
except Exception:  # No tkinter or no display available.
    _root = None

from core.character import Character
from core.config import Config
from core.events.event_types import EVENT_CONTEXT_MENU_REQUESTED, EVENT_ASSET_LOADED


def walk(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk(child)


@unittest.skipIf(_root is None, "Tk display not available")
class ContextMenuSettingsTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        from UI.context_menu import ContextMenu

        self.character = Character(bus=self.bus, pid=0)
        self.config = Config(bus=self.bus)
        self.menu = ContextMenu(bus=self.bus, character=self.character)
        self.config.load()
        self.addCleanup(self.menu._close)

    def _open_settings(self):
        self.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 200, "y": 300})
        self._button("Settings").invoke()

    def _button(self, text):
        return next(w for w in walk(self.menu.window) if isinstance(w, tk.Button) and w.cget("text") == text)

    def test_menu_keeps_kill_and_adds_settings(self):
        self.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 200, "y": 300})
        self.assertIsNotNone(self._button("Kill"))
        self.assertIsNotNone(self._button("Settings"))

    def test_settings_panel_lists_categories_and_controls(self):
        self._open_settings()

        labels = {w.cget("text") for w in walk(self.menu.window) if isinstance(w, tk.Label)}
        self.assertTrue({"Settings", "General", "Rendering", "Behavior"} <= labels)

        exposed = {s["key"] for s in Config.SETTINGS if "category" in s}
        self.assertEqual(set(self.menu.setting_vars), exposed)
        self.assertNotIn("debug", self.menu.setting_vars)
        self.assertEqual(self.menu.setting_vars["fps"].get(), "60")
        self.assertIs(self.menu.setting_vars["always_on_top"].get(), True)

    def test_spinbox_change_updates_and_persists(self):
        self._open_settings()

        spinbox = next(
            w for w in walk(self.menu.window)
            if isinstance(w, tk.Spinbox) and str(w.cget("textvariable")) == str(self.menu.setting_vars["movement.walk_speed"])
        )
        spinbox.invoke("buttonup")

        self.assertEqual(self.config.get_value("movement.walk_speed"), 6)
        stored = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(stored["movement"]["walk_speed"], 6)

    def test_typed_values_are_validated(self):
        self._open_settings()
        variable = self.menu.setting_vars["fps"]

        variable.set("abc")
        self.menu._request_change("fps", variable.get())
        self.assertEqual(self.config["fps"], 60)
        self.assertEqual(variable.get(), "60")

        variable.set("500")
        self.menu._request_change("fps", variable.get())
        self.assertEqual(self.config["fps"], 144)
        self.assertEqual(variable.get(), "144")

    def test_checkbox_toggles_setting(self):
        self._open_settings()

        checkbox = next(w for w in walk(self.menu.window) if isinstance(w, tk.Checkbutton) and w.cget("text") == "Always on top")
        checkbox.invoke()

        self.assertIs(self.config["always_on_top"], False)

    def test_back_returns_to_actions(self):
        self._open_settings()
        self._button("Back").invoke()

        self.assertIsNotNone(self._button("Kill"))
        self.assertEqual(self.menu.setting_vars, {})


@unittest.skipIf(_root is None, "Tk display not available")
class CharacterSelectionTest(TempRootTestCase):

    copy_assets = True

    def test_switching_character_reloads_assets(self):
        from render.asset_loader import AssetLoader

        shutil.copytree(self.tmp / "assets/characters/miku", self.tmp / "assets/characters/miku_copy")

        loaded = []
        self.bus.on(EVENT_ASSET_LOADED, lambda event: loaded.append(set(event.data)))

        config = Config(bus=self.bus)
        loader = AssetLoader(bus=self.bus)
        config.load()
        self.assertEqual(loader.loaded_character, "miku")

        config.set_value("selected_character", "miku_copy")
        self.assertEqual(loader.loaded_character, "miku_copy")
        self.assertEqual(len(loaded), 2)

        config.set_value("fps", 30)
        self.assertEqual(len(loaded), 2)


if __name__ == "__main__":
    unittest.main()
