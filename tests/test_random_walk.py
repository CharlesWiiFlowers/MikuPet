import random
import time
import unittest
from unittest import mock

from helpers import TempRootTestCase

from actions.random.random_walk import RandomWalk
from actions.random.start_random_action import RandomActions
from core.character import Character
from core.config import Config
from core.events.event_types import (
    ENGINE_PRE_UPDATE,
    ENGINE_UPDATE,
    EVENT_RANDOM_WALK_REQUESTED,
    WINDOW_STATE_UPDATED
)

WINDOW = {"left": 100, "right": 700, "top": 0, "bottom": 600}


class RandomWalkTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        self.character = Character(bus=self.bus, pid=0)
        self.character.width, self.character.height = 64, 100
        self.character.position = {"x": 300, "y": 500}

        self.config = Config(bus=self.bus)
        self.walk = RandomWalk(bus=self.bus, character=self.character)
        self.config.load()

        self.bus.emit(WINDOW_STATE_UPDATED, data=WINDOW)
        self.tick(RandomWalk.STANDING_FRAMES + 1)  # She has been standing still for a while.

    def tick(self, frames=1):
        for _ in range(frames):
            self.bus.emit(ENGINE_PRE_UPDATE)
            self.bus.emit(ENGINE_UPDATE)

    def request(self):
        self.bus.emit(EVENT_RANDOM_WALK_REQUESTED, source=self.character)

    def test_walks_then_returns_to_idle(self):
        random.seed(1)
        self.request()
        self.assertTrue(self.walk.active)
        self.assertTrue(self.character.is_doing_an_action)

        max_frames = round(RandomWalk.DURATION[1] * self.walk.fps) + 1
        self.tick(max_frames)

        self.assertFalse(self.walk.active)
        self.assertFalse(self.character.is_doing_an_action)
        self.assertEqual(self.character.animation_name, "idle")

    def test_never_leaves_the_window_and_keeps_its_ground(self):
        left, right = self.walk.limits()
        self.assertEqual(left, WINDOW["left"] + RandomWalk.MARGIN)
        self.assertEqual(right, WINDOW["right"] - 64 - RandomWalk.SPRITE_PADDING - RandomWalk.MARGIN)

        for seed in range(30):
            random.seed(seed)
            self.character.position = {"x": random.uniform(left, right), "y": 500}
            self.tick()
            self.request()
            xs = set()
            while self.walk.active:
                self.tick()
                x = self.character.position["x"]
                xs.add(x)
                self.assertTrue(left <= x <= right, f"seed {seed}: x={x}")
                self.assertEqual(self.character.position["y"], 500)
            self.assertGreater(len(xs), 1)

    def test_starting_inside_a_margin_only_moves_inwards(self):
        left, right = self.walk.limits()
        for seed in range(20):
            for start in (WINDOW["left"], WINDOW["left"] + 5, right + RandomWalk.MARGIN):
                random.seed(seed)
                self.character.position = {"x": start, "y": 500}
                self.tick()
                self.request()
                self.assertTrue(self.walk.active)
                low, high = min(start, left), max(start, right)
                while self.walk.active:
                    self.tick()
                    x = self.character.position["x"]
                    self.assertTrue(low <= x <= high, f"seed {seed}, start {start}: x={x}")
                    if x < left:
                        low = x  # never goes back out towards the edge
                    if x > right:
                        high = x

    def test_changes_direction_at_random(self):
        random.seed(3)
        self.walk.DURATION = (60, 60)
        self.request()
        seen = set()
        while self.walk.active:
            self.tick()
            seen.add(self.character.animation_name)
        self.assertTrue({"walk_left", "walk_right"} <= seen)

    def test_does_not_start_when_falling_outside_or_busy(self):
        self.character.position["y"] = 450  # still falling
        self.request()
        self.assertFalse(self.walk.active)

        self.tick()
        self.character.position["x"] = WINDOW["left"] - 10  # outside the window
        self.request()
        self.assertFalse(self.walk.active)

        self.character.position["x"] = 300
        self.character.is_doing_an_action = True  # sneezing
        self.request()
        self.assertFalse(self.walk.active)

        self.character.is_doing_an_action = False
        self.character.is_talking = True
        self.request()
        self.assertFalse(self.walk.active)

    def test_no_walk_without_window_or_in_narrow_window(self):
        self.walk.current_window = None
        self.request()
        self.assertFalse(self.walk.active)

        self.bus.emit(WINDOW_STATE_UPDATED, data={"left": 280, "right": 350, "top": 0, "bottom": 600})
        self.assertIsNone(self.walk.limits())
        self.request()
        self.assertFalse(self.walk.active)

    def test_waits_for_gravity_after_a_window_change(self):
        self.bus.emit(WINDOW_STATE_UPDATED, data=dict(WINDOW, bottom=900))
        self.tick(5)  # Gravity's pause: y hasn't changed yet
        self.request()
        self.assertFalse(self.walk.active)

    def test_menu_or_falling_ends_the_walk_and_frees_actions(self):
        self.request()
        self.character.has_focus = True  # right-click menu
        self.tick()
        self.assertFalse(self.walk.active)
        self.assertFalse(self.character.is_doing_an_action)

        self.character.has_focus = False
        self.tick(RandomWalk.STANDING_FRAMES + 1)
        self.request()
        self.character.position["y"] += 10  # falling to a lower window
        self.tick()
        self.assertFalse(self.walk.active)
        self.assertFalse(self.character.is_doing_an_action)
        self.assertEqual(self.character.animation_name, "idle")

    def test_drag_interrupts_the_walk(self):
        self.request()
        self.character.is_dragging = True
        self.tick()
        self.assertFalse(self.walk.active)
        self.assertFalse(self.character.is_doing_an_action)
        self.assertEqual(self.character.animation_name, "dragging")

    def test_stops_when_window_moves_away(self):
        self.request()
        self.bus.emit(WINDOW_STATE_UPDATED, data={"left": 900, "right": 1500, "top": 0, "bottom": 600})
        self.tick()
        self.assertFalse(self.walk.active)
        self.assertFalse(self.character.is_doing_an_action)


class RandomActionSchedulingTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        self.character = Character(bus=self.bus, pid=0)
        self.config = Config(bus=self.bus)
        self.actions = RandomActions(bus=self.bus, character=self.character)
        self.walk_requests = []
        self.bus.on(EVENT_RANDOM_WALK_REQUESTED, self.walk_requests.append)
        self.config.load()

    def test_walk_defaults_and_settings(self):
        self.assertEqual(
            Config.DEFAULT_CONFIG["random_actions"]["walk"],
            {"enabled": True, "min": 15, "max": 60}
        )
        keys = {setting["key"] for setting in Config.SETTINGS}
        self.assertTrue({"random_actions.walk.enabled", "random_actions.walk.min", "random_actions.walk.max"} <= keys)
        self.assertIn(("random_actions.walk.min", "random_actions.walk.max"), Config.RANGES)

    def test_one_action_at_a_time_with_a_pause_between(self):
        self.config.set_value("random_actions.sneeze.enabled", True)
        self.actions.actions["sneeze"][1] = 0
        self.actions.actions["walk"][1] = 0

        now = [1000.0]
        with mock.patch("core.character.time.monotonic", side_effect=lambda: now[0]):
            self.bus.emit(ENGINE_PRE_UPDATE)
            first = self.actions.next_action
            self.assertIn(first, ("sneeze", "walk"))
            self.character.is_doing_an_action = True  # first action running
            self.bus.emit(ENGINE_PRE_UPDATE)

            second = "walk" if first == "sneeze" else "sneeze"
            self.assertIsNone(self.actions.next_action)
            self.assertLessEqual(self.actions.actions[second][1], 0)  # still waiting

            # The first action ends, but the pause hasn't passed yet.
            self.character.is_doing_an_action = False
            now[0] += Character.ACTION_COOLDOWN / 2
            self.bus.emit(ENGINE_PRE_UPDATE)
            self.assertIsNone(self.actions.next_action)

            now[0] += Character.ACTION_COOLDOWN
            self.bus.emit(ENGINE_PRE_UPDATE)
            self.assertEqual(self.actions.next_action, second)

    def test_walk_action_is_requested_not_animated(self):
        self.actions.actions["walk"][1] = 30
        self.actions._start_random_action("walk")
        self.assertEqual(len(self.walk_requests), 1)
        self.assertFalse(self.character.is_doing_an_action)
        self.assertEqual(self.character.animation_name, "idle")
        # Nobody could walk: retried in a second instead of every frame or a whole interval later.
        self.assertEqual(self.actions.actions["walk"][1], 1)

    def test_started_walk_keeps_its_new_interval(self):
        self.bus.on(EVENT_RANDOM_WALK_REQUESTED, lambda event: setattr(self.character, "is_doing_an_action", True))
        self.actions.actions["walk"][1] = 30
        self.actions._start_random_action("walk")
        self.assertEqual(self.actions.actions["walk"][1], 30)

    def test_no_action_starts_while_talking(self):
        self.actions.actions["walk"][1] = 0
        self.character.is_talking = True
        self.bus.emit(ENGINE_PRE_UPDATE)
        self.assertIsNone(self.actions.next_action)

    def test_walk_can_be_disabled(self):
        self.config.set_value("random_actions.sneeze.enabled", False)
        self.config.set_value("random_actions.walk.enabled", False)
        self.actions.actions["walk"][1] = 0
        self.bus.emit(ENGINE_PRE_UPDATE)
        self.assertIsNone(self.actions.next_action)


if __name__ == "__main__":
    unittest.main()
