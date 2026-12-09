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
from core.events.event_types import (
    ENGINE_PRE_UPDATE,
    ENGINE_UPDATE,
    ENGINE_RENDER,
    EVENT_DRAG_END,
    WINDOW_STATE_UPDATED
)
from objects.leek import Leek

WINDOW = {"left": 0, "top": 0, "right": 800, "bottom": 600, "pid": 9}


class LeekPhysicsTest(unittest.TestCase):

    def leek(self):
        leek = Leek()
        leek.width = leek.height = 50
        leek.position = {"x": 100.0, "y": 0.0}
        return leek

    def test_falls_and_lands_on_the_window_bottom(self):
        leek = self.leek()
        speeds = []
        for _ in range(200):
            before = leek.position["y"]
            leek.update(WINDOW)
            speeds.append(leek.position["y"] - before)
        self.assertEqual(leek.position["y"], 550)
        self.assertFalse(leek.is_falling)
        self.assertLess(speeds[0], speeds[5])  # accelerates
        self.assertLessEqual(max(speeds), Leek.MAX_FALL_SPEED)
        self.assertTrue(leek.is_on_ground_of(WINDOW))

    def test_lower_window_makes_it_fall_again_higher_one_does_not(self):
        leek = self.leek()
        for _ in range(200):
            leek.update(WINDOW)

        higher = dict(WINDOW, bottom=400)
        leek.update(higher)
        self.assertEqual(leek.position["y"], 550)
        self.assertFalse(leek.is_on_ground_of(higher))

        lower = dict(WINDOW, bottom=900)
        for _ in range(200):
            leek.update(lower)
        self.assertEqual(leek.position["y"], 850)

    def test_outside_the_window_is_not_on_its_ground(self):
        leek = self.leek()
        for _ in range(200):
            leek.update(WINDOW)
        self.assertFalse(leek.is_on_ground_of(dict(WINDOW, left=300)))


@unittest.skipIf(_root is None, "Tk display not available")
class LeekWorldTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        from world.world import World

        self.world = World(bus=self.bus)
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        for entity in list(self.world.entities):
            entity.destroy()

    def load(self, characters=1, leeks=False, **extra):
        settings = {
            "startup_characters": characters,
            "random_actions": {
                "sneeze": {"enabled": False, "min": 10, "max": 90},
                "walk": {"enabled": False, "min": 15, "max": 60}
            },
            "speech_bubbles": {"enabled": False, "min": 30, "max": 120},
            "random_objects_spawn": {"leek": {"enabled": leeks, "min": 5, "max": 5}},
            **extra
        }
        (self.tmp / "data").mkdir(exist_ok=True)
        (self.tmp / "data" / "config.json").write_text(json.dumps(settings))
        self.config = Config(bus=self.bus)
        self.config.load()
        self.bus.emit(WINDOW_STATE_UPDATED, data=dict(WINDOW), source=self)
        return self.world.entities_of("character")

    def tick(self, frames=1):
        for _ in range(frames):
            self.bus.emit(ENGINE_PRE_UPDATE)
            self.bus.emit(ENGINE_UPDATE)
            self.bus.emit(ENGINE_RENDER)

    def land(self, entities, frames=80):
        for i, entity in enumerate(entities):
            entity.character.position = {"x": 100.0 + 300 * i, "y": 0.0}
        self.tick(frames)
        for entity in entities:
            self.assertEqual(entity.character.position["y"], 500)

    def drop(self, x):
        return self.world.spawn_leek({"x": x, "y": 0})

    def test_default_animations_and_settings(self):
        (miku,) = self.load()
        self.assertIn("surprise", miku.eat_leek.animations)
        self.assertIn("eat", miku.eat_leek.animations)

        self.assertEqual(Config.DEFAULT_CONFIG["random_objects_spawn"]["leek"], {"enabled": True, "min": 20, "max": 200})
        keys = {entry["key"] for entry in Config.SETTINGS if entry.get("category") == "Behavior"}
        self.assertTrue({"random_objects_spawn.leek.enabled", "random_objects_spawn.leek.min", "random_objects_spawn.leek.max"} <= keys)

    def test_surprise_walk_and_eat(self):
        (miku,) = self.load()
        self.land([miku])

        leek = self.drop(500)
        self.assertEqual(miku.character.animation_name, "surprise")
        self.assertTrue(miku.character.is_doing_an_action)

        y = miku.character.position["y"]
        seen = set()
        for _ in range(400):
            self.tick()
            seen.add(miku.character.animation_name)
            self.assertEqual(miku.character.position["y"], y)  # she stays on her ground
            if miku.character.animation_name == "eat":
                break

        self.assertIn("walk_right", seen)
        self.assertEqual(miku.character.animation_name, "eat")
        self.assertFalse(leek.alive)
        self.assertNotIn(leek, self.world.entities)
        self.assertAlmostEqual(miku.character.position["x"] + miku.character.width / 2, leek.leek.center_x, delta=1)

        for _ in range(200):
            self.tick()
            if not miku.character.is_doing_an_action:
                break
        self.assertEqual(miku.character.animation_name, "idle")
        self.assertFalse(miku.character.is_doing_an_action)

    def test_surprise_interrupts_a_stroll(self):
        (miku,) = self.load()
        self.land([miku])
        miku.bus.emit("random_walk_requested", source=miku.character)
        self.assertTrue(miku.random_walk.active)

        self.drop(500)
        self.assertFalse(miku.random_walk.active)
        self.assertEqual(miku.character.animation_name, "surprise")

    def test_only_one_character_goes_for_a_leek(self):
        first, second = self.load(characters=2)
        self.land([first, second])

        leek = self.drop(150)
        self.assertEqual(second.character.animation_name, "surprise")  # both see it fall

        hunters = []
        for _ in range(300):
            self.tick()
            hunters = [entity for entity in (first, second) if entity.eat_leek.target is leek]
            if hunters:
                break

        self.assertEqual(hunters, [first])  # the one standing on that part of the window
        self.assertIs(leek.leek.claimed_by, first.character)
        self.tick(10)
        self.assertIsNone(second.eat_leek.target)

    def test_drag_gives_up_and_frees_the_leek(self):
        (miku,) = self.load()
        self.land([miku])
        leek = self.drop(700)
        for _ in range(200):
            self.tick()
            if miku.eat_leek.target is not None:
                break
        self.assertIs(leek.leek.claimed_by, miku.character)

        miku.character.is_dragging = True
        self.tick()
        self.assertIsNone(miku.eat_leek.target)
        self.assertIsNone(leek.leek.claimed_by)
        miku.bus.emit(EVENT_DRAG_END)
        miku.character.is_dragging = False

    def test_leek_removed_while_walking(self):
        (miku,) = self.load()
        self.land([miku])
        leek = self.drop(700)
        for _ in range(200):
            self.tick()
            if miku.eat_leek.target is not None:
                break

        self.world.despawn(leek)
        self.assertIsNone(miku.eat_leek.target)
        self.assertFalse(miku.character.is_doing_an_action)
        self.assertEqual(miku.character.animation_name, "idle")

    def test_pack_switch_during_surprise(self):
        (miku,) = self.load()
        self.land([miku])
        self.drop(500)
        self.assertEqual(miku.character.animation_name, "surprise")

        animations = {name: value for name, value in miku.animation.animations.items() if name not in ("surprise", "eat")}
        miku.bus.emit("asset_loaded", data=animations)
        self.assertEqual(miku.character.animation_name, "idle")
        self.assertFalse(miku.character.is_doing_an_action)

    def test_leek_at_the_window_edge_is_reached(self):
        (miku,) = self.load()
        self.land([miku])
        # Flush with the edge: her center can't reach the leek's without crossing AutoWalk's limit.
        leek = self.drop(WINDOW["right"] - 50)
        for _ in range(600):
            self.tick()
            if not leek.alive:
                break
        self.assertFalse(leek.alive)
        self.assertLessEqual(miku.character.position["x"], WINDOW["right"] - (miku.character.width + 8))

    def test_no_leek_while_talking(self):
        (miku,) = self.load()
        self.land([miku])
        miku.character.is_talking = True
        leek = self.drop(500)
        self.assertNotEqual(miku.character.animation_name, "surprise")
        self.tick(200)
        self.assertIsNone(miku.eat_leek.target)
        self.assertTrue(leek.alive)

        miku.character.is_talking = False
        self.tick(20)
        self.assertIs(miku.eat_leek.target, leek)

    def test_character_without_leek_animations(self):
        (miku,) = self.load()
        self.land([miku])
        miku.eat_leek.animations -= {"surprise", "eat"}

        leek = self.drop(300)
        self.assertNotEqual(miku.character.animation_name, "surprise")
        for _ in range(300):
            self.tick()
            if not leek.alive:
                break
        self.assertFalse(leek.alive)
        self.assertEqual(miku.character.animation_name, "idle")
        self.assertFalse(miku.character.is_doing_an_action)

    def test_spawner(self):
        (miku,) = self.load(leeks=True)
        spawner = self.world.object_spawner
        self.assertEqual(spawner.remaining, 5)

        self.tick(5 * 60)
        leeks = self.world.entities_of_name("leek")
        self.assertEqual(len(leeks), 1)
        x = leeks[0].leek.position["x"]
        self.assertTrue(WINDOW["left"] + spawner.MARGIN <= x <= WINDOW["right"] - spawner.MARGIN - leeks[0].leek.width)
        self.assertEqual(leeks[0].leek.position["y"] <= WINDOW["bottom"], True)

        # Never more leeks than characters.
        self.assertIsNone(spawner.spawn_leek())

        self.config.set_value("random_objects_spawn.leek.enabled", False)
        self.assertFalse(spawner.settings["enabled"])

    def test_unclaimed_leek_expires(self):
        self.load(characters=1)
        leek = self.drop(300)
        leek.spawned_at -= leek.LIFETIME + 1
        self.tick()
        self.assertFalse(leek.alive)
        # Removing a leek doesn't close MikuPet.
        self.assertEqual(self.emitted("action_requested_kill"), [])


if __name__ == "__main__":
    unittest.main()
