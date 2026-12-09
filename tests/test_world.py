import json
import unittest
from unittest import mock

from helpers import TempRootTestCase

try:
    import tkinter as tk
    _root = tk.Tk()
    _root.withdraw()
except Exception:  # No tkinter or no display available.
    _root = None

from core.config import Config
from core.events.event_bus import EventBus
from core.events.event_types import (
    ENGINE_UPDATE,
    EVENT_ACTION_REQUESTED_KILL,
    EVENT_ACTION_REQUESTED_KILL_ALL,
    EVENT_CHARACTER_CLICKED,
    EVENT_CONFIG_CHANGE_REQUESTED,
    EVENT_CONTEXT_MENU_REQUESTED,
    EVENT_SPAWN_REQUESTED,
    WINDOW_STATE_UPDATED
)


class EventBusTest(unittest.TestCase):

    def test_off_and_changes_during_emit(self):
        bus = EventBus()
        calls = []

        def late(event):
            calls.append("late")

        def first(event):
            calls.append("first")
            bus.off("tick", first)
            bus.on("tick", late)  # subscribed during delivery: runs from the next emit

        bus.on("tick", first)
        bus.emit("tick")
        bus.emit("tick")
        self.assertEqual(calls, ["first", "late"])


@unittest.skipIf(_root is None, "Tk display not available")
class WorldTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        from world.world import World

        self.world = World(bus=self.bus)
        self.addCleanup(self._cleanup)

        self.app_killed = []
        self.bus.on(EVENT_ACTION_REQUESTED_KILL, self.app_killed.append)

    def _cleanup(self):
        for entity in list(self.world.entities):
            entity.destroy()

    def load(self, **settings):
        if settings:
            (self.tmp / "data").mkdir(exist_ok=True)
            (self.tmp / "data" / "config.json").write_text(json.dumps(settings))
        self.config = Config(bus=self.bus)
        self.config.load()
        return self.world.entities_of("character")

    def test_starts_with_one_character_by_default(self):
        self.assertEqual(Config.DEFAULT_CONFIG["startup_characters"], 1)
        characters = self.load()
        self.assertEqual(len(characters), 1)
        self.assertEqual(characters[0].asset_loader.loaded_character, "miku")

    def test_startup_count_comes_from_settings(self):
        characters = self.load(startup_characters=3)
        self.assertEqual(len(characters), 3)
        xs = [entity.character.position["x"] for entity in characters]
        self.assertEqual(len(set(xs)), 3)

        # Each one got the config and has its own window.
        for entity in characters:
            self.assertEqual(entity.random.fps, 60)
            self.assertTrue(entity.render.root.winfo_exists())

        self.assertEqual(self.config.get_value("startup_characters"), 3)
        self.config.set_value("startup_characters", 99)
        self.assertEqual(self.config.get_value("startup_characters"), 10)

    def test_characters_are_independent(self):
        first, second = self.load(startup_characters=2)

        first.bus.emit(EVENT_CHARACTER_CLICKED)
        self.assertTrue(first.click_reaction.hop)
        self.assertFalse(second.click_reaction.hop)
        self.assertIsNot(first.character, second.character)

        # World events reach everyone.
        self.bus.emit(WINDOW_STATE_UPDATED, data={"left": 0, "top": 0, "right": 800, "bottom": 600, "pid": 9})
        self.assertEqual(first.gravity.current_window["bottom"], 600)
        self.assertEqual(second.gravity.current_window["bottom"], 600)

    def test_setting_change_from_one_character_reaches_all(self):
        first, second = self.load(startup_characters=2)
        first.bus.emit(EVENT_CONFIG_CHANGE_REQUESTED, data={"key": "fps", "value": 30})
        self.assertEqual(self.config.get_value("fps"), 30)
        self.assertEqual(second.random.fps, 30)

    def test_spawn_next_to_character_and_late_comer_is_up_to_date(self):
        (first,) = self.load()
        self.bus.emit(WINDOW_STATE_UPDATED, data={"left": 0, "top": 0, "right": 800, "bottom": 600, "pid": 9})

        first.bus.emit(EVENT_SPAWN_REQUESTED, data={"character": "miku", "x": 150, "y": 40})
        characters = self.world.entities_of("character")
        self.assertEqual(len(characters), 2)

        spawned = characters[1]
        self.assertEqual(spawned.character.position, {"x": 150.0, "y": 40.0})
        self.assertEqual(spawned.character_name, "miku")
        self.assertEqual(spawned.asset_loader.loaded_character, "miku")
        self.assertEqual(spawned.gravity.current_window["bottom"], 600)

    def test_open_menu_counts_as_focus(self):
        (first,) = self.load()
        self.assertFalse(self.world.has_focus())
        first.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 200, "y": 300})
        # The sprite window loses focus to the menu.
        first.character.has_focus = False
        self.assertTrue(self.world.has_focus())
        first.context_menu._close()
        self.assertFalse(self.world.has_focus())

    def test_spawn_limit(self):
        self.load()
        for _ in range(20):
            self.world.spawn_character()
        self.assertEqual(len(self.world.entities_of("character")), self.world.MAX_CHARACTERS)

    def test_kill_removes_one_and_the_last_closes_the_app(self):
        first, second = self.load(startup_characters=2)
        window = first.render.root

        first.bus.emit(EVENT_ACTION_REQUESTED_KILL)
        self.assertEqual(self.world.entities_of("character"), [second])
        self.assertFalse(first.alive)
        self.assertFalse(window.winfo_exists())
        self.assertEqual(self.app_killed, [])

        # A removed character no longer hears the world.
        with mock.patch.object(first.bus, "emit") as emit:
            self.bus.emit(ENGINE_UPDATE)
            emit.assert_not_called()

        second.bus.emit(EVENT_ACTION_REQUESTED_KILL)
        self.assertEqual(self.world.entities, [])
        self.assertEqual(len(self.app_killed), 1)

    def test_kill_frees_the_window_masks(self):
        first, _ = self.load(startup_characters=2)
        shape = mock.Mock()
        first.render.window_shape = shape
        first.bus.emit(EVENT_ACTION_REQUESTED_KILL)
        shape.destroy.assert_called_once()

    def test_kill_all(self):
        first, _, _ = self.load(startup_characters=3)
        first.bus.emit(EVENT_ACTION_REQUESTED_KILL_ALL)
        self.assertEqual(self.world.entities, [])
        self.assertEqual(len(self.app_killed), 1)

    def test_fixed_character_ignores_selected_character_changes(self):
        from render.asset_loader import AssetLoader

        loader = AssetLoader(bus=EventBus(), character_name="miku")
        loader.loaded_character = "miku"
        with mock.patch.object(loader, "load_character_assets") as load:
            loader._on_config_updated(mock.Mock(source={"selected_character": "other"}))
            load.assert_not_called()

        follower = AssetLoader(bus=EventBus())
        follower.loaded_character = "miku"
        with mock.patch.object(follower, "load_character_assets") as load:
            follower._on_config_updated(mock.Mock(source={"selected_character": "other"}))
            load.assert_called_once()

    def test_menu_spawn_and_kill_all_buttons(self):
        first, second = self.load(startup_characters=2)
        menu = first.context_menu
        first.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 200, "y": 300})

        def buttons():
            found = {}
            stack = [menu.window]
            while stack:
                widget = stack.pop()
                stack.extend(widget.winfo_children())
                if isinstance(widget, tk.Button):
                    found[widget.cget("text")] = widget
            return found

        self.assertTrue({"Spawn", "Kill", "Kill all", "Settings"} <= set(buttons()))

        first.character.position = {"x": 100, "y": 50}
        first.character.width = 64
        buttons()["Spawn"].invoke()
        buttons()["Miku"].invoke()

        characters = self.world.entities_of("character")
        self.assertEqual(len(characters), 3)
        self.assertEqual(characters[2].character.position["x"], 174.0)

        second.bus.emit(EVENT_ACTION_REQUESTED_KILL)
        characters[2].bus.emit(EVENT_ACTION_REQUESTED_KILL)
        first.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 200, "y": 300})
        self.assertNotIn("Kill all", buttons())


if __name__ == "__main__":
    unittest.main()
