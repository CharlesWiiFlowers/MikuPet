import time

from core.events.event_bus import EventBus
from core.events.event_types import EVENT_SPRITE_FRAME_CHANGED, EVENT_CHARACTER_ANIMATION_CHANGED, ENGINE_PRE_UPDATE, EVENT_ON_FOCUS, EVENT_FOCUS_LOST

class Character():
    ACTION_COOLDOWN = 2.0  # seconds of rest between two random actions

    def __init__(self, bus:EventBus, pid:int) -> None:
        self.bus = bus

        self.PID = pid

        self.position: dict[str, float] = {"x": 0, "y": 0}
        self.width = 0
        self.height = 0

        self.has_focus = False
        self.is_dragging = False
        self.animation_name = "idle"
        self.is_doing_an_action = False
        self.is_talking = False
        self.last_busy_at = float("-inf")

        self.bus.on(
            EVENT_SPRITE_FRAME_CHANGED,
            self._on_sprite_changed
        )

        self.bus.on(
            ENGINE_PRE_UPDATE,
            self._pre_update
        )

    def change_animation(self, animation_name:str):
        if self.animation_name == animation_name: return
        
        self.animation_name = animation_name

        self.bus.emit(
            EVENT_CHARACTER_ANIMATION_CHANGED,
            source=self
        )

    def is_busy(self) -> bool:
        return self.is_doing_an_action or self.is_talking or self.is_dragging

    def can_start_action(self) -> bool:
        """Random actions never overlap and always leave a short pause between them."""
        return (
            not self.is_busy()
            and time.monotonic() - self.last_busy_at >= self.ACTION_COOLDOWN
        )

    def _pre_update(self, event):
        if self.is_dragging:
            # Dragging interrupts any one-shot action (sneeze, reaction) before it can finish.
            self.change_animation("dragging")
            self.is_doing_an_action = False

        if self.is_busy():
            self.last_busy_at = time.monotonic()

    def _on_sprite_changed(self, event):
        self.width = event.data.width()
        self.height = event.data.height()

    def set_focus(self, enable:bool=True):
        self.has_focus = enable

        self.bus.emit(
            EVENT_ON_FOCUS if self.has_focus else EVENT_FOCUS_LOST,
            source=self
        )

    def get_PID(self):
        return self.PID