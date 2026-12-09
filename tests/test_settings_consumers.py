import unittest
from types import SimpleNamespace
from unittest import mock

from helpers import TempRootTestCase

from core.character import Character
from core.config import Config
from core.engine import Engine
from core.events.event_types import ENGINE_PRE_UPDATE, ENGINE_UPDATE, WINDOW_STATE_UPDATED
from actions.auto_walk import AutoWalk
from actions.gravity import Gravity
from actions.walk_up import WalkUp
from actions.random.start_random_action import RandomActions
from render.animation import Animation
from render.renderer import Renderer
from utils.logger import Logger

WINDOW = {"left": 100, "top": 0, "right": 900, "bottom": 700, "pid": 1}


class SettingsConsumersTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        self.character = Character(bus=self.bus, pid=0)
        self.config = Config(bus=self.bus)

    def _window(self):
        self.bus.emit(WINDOW_STATE_UPDATED, data=dict(WINDOW))

    def test_walk_speed(self):
        walk = AutoWalk(bus=self.bus, character=self.character)
        self.config.load()
        self._window()

        self.character.position["x"] = 0
        walk.update(None)
        self.assertEqual(self.character.position["x"], 5)

        self.config.set_value("movement.walk_speed", 12)
        walk.update(None)
        self.assertEqual(self.character.position["x"], 17)

    def test_gravity(self):
        gravity = Gravity(bus=self.bus, character=self.character)
        self.config.load()
        self._window()
        gravity.frames_to_wait = 0

        self.character.position["y"] = 100
        gravity.update(None)
        self.assertEqual(self.character.position["y"], 110)

        self.config.set_value("movement.gravity", 25)
        gravity.update(None)
        self.assertEqual(self.character.position["y"], 135)

    def test_climb_speed(self):
        walk_up = WalkUp(bus=self.bus, character=self.character)
        self.config.load()
        self._window()
        self.character.height = 100

        self.character.position["y"] = 700
        walk_up.update(None)
        self.assertEqual(self.character.position["y"], 695)

        self.config.set_value("movement.climb_speed", 8)
        walk_up.update(None)
        self.assertEqual(self.character.position["y"], 687)

    def test_fps_drives_engine_and_animation(self):
        engine = Engine(bus=self.bus)
        animation = Animation(bus=self.bus, sprite=mock.Mock(), character=self.character)
        self.config.load()

        self.assertEqual(engine.fps, 60)
        self.assertAlmostEqual(engine.frame_time, 1 / 60)
        self.assertAlmostEqual(animation.delta_time, 1 / 60)

        self.config.set_value("fps", 30)

        self.assertEqual(engine.fps, 30)
        self.assertAlmostEqual(engine.frame_time, 1 / 30)
        self.assertAlmostEqual(animation.delta_time, 1 / 30)

    def test_debug_controls_detailed_log(self):
        logger = Logger(bus=self.bus)
        self.config.load()
        self.assertTrue(logger.debug)

        self.config["debug"] = False
        self.assertFalse(logger.debug)

        logger.log_long_file.unlink(missing_ok=True)
        self.bus.emit("something_happened", source=self)
        self.bus.on("something_happened", lambda event: None)
        self.bus.emit("something_happened", source=self)
        self.assertTrue(logger.log_file.exists())
        self.assertFalse(logger.log_long_file.exists())

    def test_sneeze_can_be_disabled(self):
        random_actions = RandomActions(bus=self.bus, character=self.character)
        self.config.load()

        self.config.set_value("random_actions.walk.enabled", False)
        self.config.set_value("random_actions.sneeze.enabled", False)
        for _ in range(200):
            self.bus.emit(ENGINE_PRE_UPDATE)
            self.assertIsNone(random_actions.next_action)

        self.config.set_value("random_actions.sneeze.enabled", True)
        self.bus.emit(ENGINE_PRE_UPDATE)
        self.assertEqual(random_actions.next_action, "sneeze")

    def test_sneeze_interval_and_countdown_preserved_on_update(self):
        random_actions = RandomActions(bus=self.bus, character=self.character)
        self.config.load()

        self.config.set_value("random_actions.sneeze.min", 40)
        self.config.set_value("random_actions.sneeze.max", 40)
        self.bus.emit(ENGINE_PRE_UPDATE)
        self.assertEqual(random_actions.actions["sneeze"][1], 40)

        self.config.set_value("movement.walk_speed", 7)
        self.assertEqual(random_actions.actions["sneeze"][1], 40)

        self.config.set_value("random_actions.sneeze.max", 15)
        self.assertEqual(random_actions.actions["sneeze"][1], 15)

    def test_always_on_top(self):
        renderer = Renderer.__new__(Renderer)
        renderer.root = mock.Mock()
        self.bus.on("config_loaded", renderer._load_config)
        self.bus.on("config_updated", renderer._load_config)

        self.config.load()
        renderer.root.attributes.assert_called_with("-topmost", True)

        self.config.set_value("always_on_top", False)
        renderer.root.attributes.assert_called_with("-topmost", False)


    def test_animation_frame_resets_when_assets_reload(self):
        animation = Animation(bus=self.bus, sprite=mock.Mock(), character=self.character)
        self.character.animation_name = "idle"
        animation.current_animation_frame = 7

        animation._load_assets(SimpleNamespace(data={"idle": SimpleNamespace(frames=["a", "b"])}))

        self.assertEqual(animation.current_animation_frame, 0)
        self.assertEqual(animation.current_animation_vector, ["a", "b"])


if __name__ == "__main__":
    unittest.main()
