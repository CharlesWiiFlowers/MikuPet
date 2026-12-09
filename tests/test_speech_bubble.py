import json
import unittest
from unittest import mock

from helpers import REPO_ROOT, TempRootTestCase

try:
    import tkinter as tk
    _root = tk.Tk()
    _root.withdraw()
except Exception:  # No tkinter or no display available.
    _root = None

from core.character import Character
from core.config import Config
from core.events.event_types import (
    ENGINE_UPDATE,
    ENGINE_RENDER,
    EVENT_METADATA_ASSET_LOADED,
    EVENT_SPEECH_REQUESTED,
    EVENT_CONTEXT_MENU_REQUESTED
)


@unittest.skipIf(_root is None, "Tk display not available")
class SpeechBubbleTest(TempRootTestCase):

    def setUp(self):
        super().setUp()
        from UI.speech_bubble import SpeechBubble

        self.character = Character(bus=self.bus, pid=0)
        self.character.position = {"x": 300, "y": 400}
        self.character.width, self.character.height = 64, 100

        self.config = Config(bus=self.bus)
        self.bubble = SpeechBubble(bus=self.bus, character=self.character)
        self.addCleanup(self.bubble.hide)
        self.config.load()

    def load_character(self, data):
        self.bus.emit(EVENT_METADATA_ASSET_LOADED, data=data)

    def tick(self, frames=1):
        for _ in range(frames):
            self.bus.emit(ENGINE_UPDATE)

    def test_defaults(self):
        self.assertTrue(self.config.get_value("speech_bubbles.enabled"))
        self.assertEqual(self.config.get_value("speech_bubbles.min"), 30)
        self.assertEqual(self.config.get_value("speech_bubbles.max"), 120)

    def test_miku_has_phrases(self):
        data = json.loads((REPO_ROOT / "assets/characters/miku/character.json").read_text(encoding="utf-8"))
        self.load_character(data)
        self.assertEqual(self.bubble.phrases, data["phrases"])
        self.assertGreater(len(self.bubble.phrases), 0)

    def test_invalid_phrases_are_ignored(self):
        self.load_character({"phrases": ["Hi!", "", "  ", 3, None]})
        self.assertEqual(self.bubble.phrases, ["Hi!"])

        self.load_character({"phrases": "not a list"})
        self.assertEqual(self.bubble.phrases, [])

        self.load_character({"animations": {}})
        self.assertEqual(self.bubble.phrases, [])

    def test_random_phrase_after_countdown(self):
        self.load_character({"phrases": ["Hi!"]})
        self.bubble.countdown = 3 / self.bubble.fps

        with mock.patch.object(self.bubble, "say") as say:
            self.tick(2)
            say.assert_not_called()
            self.tick()
            say.assert_called_once_with("Hi!")

        low, high = self.bubble.interval
        self.assertTrue(low <= self.bubble.countdown <= high)

    def test_phrase_waits_for_other_actions_and_marks_talking(self):
        self.load_character({"phrases": ["Hi!"]})
        self.bubble.countdown = 1 / self.bubble.fps
        self.character.is_doing_an_action = True  # e.g. sneezing

        self.tick(30)
        self.assertIsNone(self.bubble.window)
        self.assertEqual(self.bubble.countdown, 0)

        self.character.is_doing_an_action = False
        self.character.last_busy_at = float("-inf")
        self.tick()
        self.assertIsNotNone(self.bubble.window)
        self.assertTrue(self.character.is_talking)

        self.bubble.hide()
        self.assertFalse(self.character.is_talking)

    def test_countdown_is_in_seconds_and_follows_interval_changes(self):
        self.bubble.countdown = 50
        self.config.set_value("fps", 120)
        self.assertEqual(self.bubble.countdown, 50)

        self.config.set_value("speech_bubbles.min", 100)
        self.assertTrue(100 <= self.bubble.countdown <= 120)

    def test_no_phrase_when_disabled_dragging_or_menu_open(self):
        self.load_character({"phrases": ["Hi!"]})

        with mock.patch.object(self.bubble, "say") as say:
            self.config.set_value("speech_bubbles.enabled", False)
            self.bubble.countdown = 1 / self.bubble.fps
            self.tick(3)

            self.config.set_value("speech_bubbles.enabled", True)
            self.character.is_dragging = True
            self.bubble.countdown = 1 / self.bubble.fps
            self.tick(3)

            self.character.is_dragging = False
            self.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 0, "y": 0})
            self.bubble.countdown = 1 / self.bubble.fps
            self.tick(3)

            say.assert_not_called()

    def test_phrases_resume_after_menu_closes_and_ignore_focus(self):
        self.load_character({"phrases": ["Hi!"]})
        self.bus.emit(EVENT_CONTEXT_MENU_REQUESTED, data={"x": 0, "y": 0})
        self.character.set_focus(False)

        # Miku keeps keyboard focus after a click or drag; that shouldn't pause phrases.
        self.character.has_focus = True
        self.bubble.countdown = 1 / self.bubble.fps

        with mock.patch.object(self.bubble, "say") as say:
            self.tick(3)
        say.assert_called_once_with("Hi!")

    def test_no_phrase_without_phrases(self):
        self.load_character({})
        self.bubble.countdown = 1 / self.bubble.fps

        with mock.patch.object(self.bubble, "say") as say:
            self.tick(3)
        say.assert_not_called()

    def test_bubble_style_position_and_hide(self):
        self.bus.emit(EVENT_SPEECH_REQUESTED, data="Hello!")
        window = self.bubble.window
        self.assertIsNotNone(window)

        label = window.winfo_children()[0]
        self.assertEqual(label.cget("text"), "Hello!")
        self.assertEqual(label.cget("bg").upper(), "#FFFFFF")
        self.assertEqual(window.cget("bg").upper(), "#39C5BB")

        self.bus.emit(ENGINE_RENDER)
        window.update_idletasks()
        _, x, y = window.geometry().split("+")
        self.assertLess(int(y), 400 - self.bubble.padding[1])

        self.tick(self.bubble.hide_in)
        self.assertIsNone(self.bubble.window)

    def test_disabling_hides_visible_bubble(self):
        self.bubble.say("Hello!")
        self.config.set_value("speech_bubbles.enabled", False)
        self.assertIsNone(self.bubble.window)

    def test_interval_is_validated(self):
        self.config.set_value("speech_bubbles.min", 1)
        self.assertEqual(self.config.get_value("speech_bubbles.min"), 5)

        self.config.set_value("speech_bubbles.max", 6)
        self.config.set_value("speech_bubbles.min", 100)
        self.assertLessEqual(self.config.get_value("speech_bubbles.min"), self.config.get_value("speech_bubbles.max"))


if __name__ == "__main__":
    unittest.main()
