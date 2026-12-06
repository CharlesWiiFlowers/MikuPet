import unittest
from types import SimpleNamespace
from unittest import mock

from helpers import TempRootTestCase

try:
    import tkinter as tk
    _root = tk.Tk()
    _root.withdraw()
except Exception:  # No tkinter or no display available.
    _root = None

from actions.click_reaction import ClickReaction
from core.character import Character
from core.events.event_types import EVENT_ASSET_LOADED, EVENT_CHARACTER_CLICKED, ENGINE_PRE_UPDATE, ENGINE_UPDATE


class ClickReactionTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        self.character = Character(bus=self.bus, pid=0)
        self.character.position = {"x": 100, "y": 500}
        self.reaction = ClickReaction(bus=self.bus, character=self.character)

    def click(self):
        self.bus.emit(EVENT_CHARACTER_CLICKED)

    def tick(self, frames=1):
        for _ in range(frames):
            self.bus.emit(ENGINE_UPDATE)

    def test_hop_rises_and_lands_where_it_started(self):
        self.bus.emit(EVENT_ASSET_LOADED, data={"idle": object()})
        self.click()

        heights = []
        for _ in range(ClickReaction.HOP_FRAMES):
            self.tick()
            heights.append(500 - self.character.position["y"])

        self.assertEqual(max(heights), ClickReaction.HOP_HEIGHT)
        self.assertEqual(self.character.position["y"], 500)
        self.assertEqual(self.reaction.hop, [])

    def test_plays_reaction_animation_when_available(self):
        self.bus.emit(EVENT_ASSET_LOADED, data={"idle": object(), "reaction": object()})
        self.click()

        self.assertEqual(self.character.animation_name, "reaction")
        self.assertTrue(self.character.is_doing_an_action)
        self.assertEqual(self.reaction.hop, [])

    def test_switching_to_character_without_reaction_stops_it(self):
        self.bus.emit(EVENT_ASSET_LOADED, data={"idle": object(), "reaction": object()})
        self.click()

        self.bus.emit(EVENT_ASSET_LOADED, data={"idle": object()})

        self.assertEqual(self.character.animation_name, "idle")
        self.assertFalse(self.character.is_doing_an_action)

    def test_dragging_releases_the_action_lock(self):
        self.bus.emit(EVENT_ASSET_LOADED, data={"idle": object(), "reaction": object()})
        self.click()

        self.character.is_dragging = True
        self.bus.emit(ENGINE_PRE_UPDATE)

        self.assertEqual(self.character.animation_name, "dragging")
        self.assertFalse(self.character.is_doing_an_action)

    def test_ignored_during_another_action(self):
        self.character.is_doing_an_action = True
        self.click()
        self.assertEqual(self.reaction.hop, [])

    def test_dragging_cancels_hop(self):
        self.click()
        self.tick(3)
        self.character.is_dragging = True
        self.tick()
        self.assertEqual(self.reaction.hop, [])


@unittest.skipIf(_root is None, "Tk display not available")
class RendererClickTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        from render.renderer import Renderer

        self.renderer = Renderer(bus=self.bus, character=Character(bus=self.bus, pid=0))
        self.addCleanup(self.renderer.root.destroy)

        self.clicks = []
        self.bus.on(EVENT_CHARACTER_CLICKED, self.clicks.append)

    def press_and_release(self, start, end):
        with mock.patch("render.renderer.force_focus"):
            self.renderer._on_mouse_press(SimpleNamespace(x=10, y=10, x_root=start[0], y_root=start[1]))
        self.renderer._on_mouse_release(SimpleNamespace(x_root=end[0], y_root=end[1]))

    def test_click_emits_event(self):
        self.press_and_release((300, 300), (302, 301))
        self.assertEqual(len(self.clicks), 1)

    def test_drag_back_to_start_does_not_emit_click(self):
        with mock.patch("render.renderer.force_focus"):
            self.renderer._on_mouse_press(SimpleNamespace(x=10, y=10, x_root=300, y_root=300))
        self.renderer._on_drag(SimpleNamespace(x_root=400, y_root=350))
        self.renderer._on_mouse_release(SimpleNamespace(x_root=301, y_root=300))
        self.assertEqual(self.clicks, [])

    def test_drag_does_not_emit_click(self):
        self.press_and_release((300, 300), (400, 250))
        self.assertEqual(self.clicks, [])


if __name__ == "__main__":
    unittest.main()
