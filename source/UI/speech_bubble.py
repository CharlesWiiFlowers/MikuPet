"""
Speech bubbles with random phrases.

Phrases belong to each character and are read from the "phrases" list in its
character.json. Other systems can make the character talk by emitting
EVENT_SPEECH_REQUESTED with the text as data.
"""

import random
import tkinter as tk

from core.character import Character
from systems.monitor_bounds import work_area
from core.events.event_bus import EventBus
from core.events.event_types import (
    ENGINE_RENDER,
    ENGINE_UPDATE,
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    EVENT_CONTEXT_MENU_REQUESTED,
    EVENT_FOCUS_LOST,
    EVENT_METADATA_ASSET_LOADED,
    EVENT_ON_PADDING_CHANGE,
    EVENT_SPEECH_REQUESTED
)


class SpeechBubble:

    BACKGROUND = "#FFFFFF"
    BORDER = "#39C5BB"
    TEXT = "#2E3A59"
    FONT = ("Segoe UI", 10)
    WRAP_LENGTH = 180
    GAP = 6

    def __init__(self, bus: EventBus, character: Character):
        self.bus = bus
        self.character = character

        self.phrases = []
        self.enabled = True
        self.interval = (30, 120)
        self.fps = 60
        self.padding = [10, 10]

        self.countdown = None   # seconds until the next random phrase
        self.hide_in = 0        # frames until the visible bubble hides

        self.window = None
        self.menu_open = False

        self.bus.on(EVENT_METADATA_ASSET_LOADED, self._load_phrases)
        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)
        self.bus.on(EVENT_ON_PADDING_CHANGE, self._on_padding_changed)
        self.bus.on(EVENT_SPEECH_REQUESTED, self._on_speech_requested)
        # The context menu calls character.set_focus() when it opens and set_focus(False) when it closes.
        self.bus.on(EVENT_CONTEXT_MENU_REQUESTED, self._on_menu_opened)
        self.bus.on(EVENT_FOCUS_LOST, self._on_menu_closed)
        self.bus.on(ENGINE_UPDATE, self._update)
        self.bus.on(ENGINE_RENDER, self._render)

    def _load_phrases(self, event):
        phrases = event.data.get("phrases", []) if isinstance(event.data, dict) else []

        if not isinstance(phrases, list):
            phrases = []

        self.phrases = [phrase for phrase in phrases if isinstance(phrase, str) and phrase.strip()]

    def _load_config(self, event):
        config = event.source

        self.fps = config.get_value("fps", self.fps)
        self.enabled = config.get_value("speech_bubbles.enabled", self.enabled)

        interval = (
            config.get_value("speech_bubbles.min", self.interval[0]),
            config.get_value("speech_bubbles.max", self.interval[1])
        )

        # Keep a running countdown when unrelated settings change.
        if self.countdown is None or interval != self.interval:
            self.interval = interval
            self._schedule()

        if not self.enabled:
            self.hide()

    def _on_padding_changed(self, event):
        self.padding = event.data

    def _on_menu_opened(self, event):
        self.menu_open = True

    def _on_menu_closed(self, event):
        self.menu_open = False

    def _on_speech_requested(self, event):
        self.say(event.data)

    def _schedule(self):
        self.countdown = random.randint(*self.interval)

    def _update(self, event):
        if self.window is not None:
            self.hide_in -= 1

            if self.hide_in <= 0:
                self.hide()
            return

        if not self.enabled or not self.phrases:
            return

        # Don't interrupt dragging or the open context menu.
        if self.character.is_dragging or self.menu_open:
            return

        if self.countdown is None:
            self._schedule()

        self.countdown -= 1 / self.fps

        # Less than half a frame left (avoids float rounding leaving a tiny remainder).
        if self.countdown < 0.5 / self.fps:
            # Wait for the current action (sneeze, walk...) to finish.
            if not self.character.can_start_action():
                self.countdown = 0
                return

            self._schedule()
            self.say(random.choice(self.phrases))

    def say(self, text: str):
        if not isinstance(text, str) or not text.strip():
            return

        self.hide()

        self.window = tk.Toplevel()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg=self.BORDER)

        label = tk.Label(
            self.window,
            text=text,
            bg=self.BACKGROUND,
            fg=self.TEXT,
            font=self.FONT,
            wraplength=self.WRAP_LENGTH,
            justify="center",
            padx=10,
            pady=6
        )
        label.pack(padx=2, pady=2)

        for widget in (self.window, label):
            widget.bind("<Button-1>", lambda event: self.hide())

        # Long phrases stay a bit longer: 2 s + 60 ms per character, up to 8 s.
        self.hide_in = int(min(8.0, 2.0 + 0.06 * len(text)) * self.fps)
        self.character.is_talking = True

        self._render(None)

    def hide(self):
        if self.window is None:
            return

        self.character.is_talking = False

        try:
            self.window.destroy()
        except tk.TclError:
            pass

        self.window = None

    def _render(self, event):
        if self.window is None:
            return

        try:
            self.window.update_idletasks()

            width = self.window.winfo_reqwidth()
            height = self.window.winfo_reqheight()

            # Same origin as the character window (see Renderer._on_render).
            left = self.character.position["x"] + self.padding[0]
            top = self.character.position["y"] - self.padding[1]

            center_x = int(left + self.character.width / 2)

            x = int(center_x - width / 2)
            y = int(top - height - self.GAP)

            # Keep the bubble on the monitor Miku is on.
            area_left, area_top, area_width, _ = work_area(self.window, center_x, int(top + self.character.height / 2))
            x = max(area_left, min(x, area_left + area_width - width))

            if y < area_top:
                y = int(top + self.character.height + self.GAP)

            self.window.geometry(f"+{x}+{y}")
        except tk.TclError:
            self.window = None
