import math

from core.character import Character
from core.events.event_bus import EventBus
from core.events.event_types import EVENT_ASSET_LOADED, EVENT_CHARACTER_CLICKED, ENGINE_UPDATE


class ClickReaction:
    """
    Reacts when the character is clicked (pressed and released without dragging).

    Plays the character's "reaction" animation when its character.json defines
    one (use "loop": 1 so it returns to idle); otherwise the character hops.
    """

    ANIMATION = "reaction"
    HOP_HEIGHT = 24
    HOP_FRAMES = 16

    def __init__(self, bus: EventBus, character: Character) -> None:
        self.bus = bus
        self.character = character

        self.has_animation = False
        self.hop = []  # remaining per-frame y deltas

        self.bus.on(EVENT_ASSET_LOADED, self._on_assets_loaded)
        self.bus.on(EVENT_CHARACTER_CLICKED, self._on_click)
        self.bus.on(ENGINE_UPDATE, self._update)

    def _on_assets_loaded(self, event):
        self.has_animation = isinstance(event.data, dict) and self.ANIMATION in event.data

        # The new character can't keep playing a reaction it doesn't have.
        if not self.has_animation and self.character.animation_name == self.ANIMATION:
            self.character.change_animation("idle")
            self.character.is_doing_an_action = False

    def _on_click(self, event):
        if self.character.is_doing_an_action or self.hop:
            return

        if self.has_animation:
            self.character.is_doing_an_action = True
            self.character.change_animation(self.ANIMATION)
        else:
            self.character.change_animation("idle")
            self.hop = self.hop_deltas(self.HOP_HEIGHT, self.HOP_FRAMES)

    @staticmethod
    def hop_deltas(height: int, frames: int) -> list[int]:
        """Per-frame y changes of an arc that rises `height` px and lands where it started."""
        heights = [round(height * math.sin(math.pi * i / frames)) for i in range(frames + 1)]
        return [heights[i] - heights[i + 1] for i in range(frames)]

    def _update(self, event):
        if not self.hop:
            return

        if self.character.is_dragging:
            self.hop = []
            return

        self.character.position["y"] += self.hop.pop(0)
