import math
import random

from core.events.event_bus import EventBus
from core.events.event_types import ENGINE_UPDATE, WINDOW_STATE_UPDATED, EVENT_CONFIG_LOADED, EVENT_CONFIG_UPDATE, EVENT_RANDOM_WALK_REQUESTED, EVENT_ACTION_INTERRUPT_REQUESTED
from core.character import Character


class RandomWalk:
    """
    Random action: Miku strolls along the bottom of the active window, changing
    direction (or stopping for a moment) at random, and never leaves the window.
    """

    MARGIN = 20                 # px kept free on each side of the window
    SPRITE_PADDING = 8          # same right-side allowance AutoWalk uses
    DURATION = (2.0, 8.0)       # seconds the whole walk lasts
    SEGMENT = (0.5, 2.5)        # seconds before picking a new direction
    DIRECTIONS = (-1, -1, 1, 1, 0)  # left, right or a short pause
    STANDING_FRAMES = 10        # still frames before she counts as standing (Gravity pauses 5 after a window change)

    def __init__(self, bus: EventBus, character: Character) -> None:
        self.bus = bus
        self.character = character

        self.current_window = None
        self.walk_speed = 5
        self.fps = 60

        self.active = False
        self.remaining_frames = 0
        self.segment_frames = 0
        self.direction = 0
        self.last_y = None
        self.standing_frames = 0

        self.bus.on(ENGINE_UPDATE, self._update)
        self.bus.on(WINDOW_STATE_UPDATED, self._update_window_state)
        self.bus.on(EVENT_RANDOM_WALK_REQUESTED, self._on_requested)
        self.bus.on(EVENT_ACTION_INTERRUPT_REQUESTED, self._on_interrupt)
        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)

    def _load_config(self, event):
        self.walk_speed = event.source.get_value("movement.walk_speed", self.walk_speed)
        self.fps = event.source.get_value("fps", self.fps)

    def _update_window_state(self, event):
        self.current_window = event.data
        self.standing_frames = 0  # she may be about to fall to the new window

    @property
    def speed(self) -> int:
        # A stroll: half the walking speed AutoWalk uses to reach a window.
        return max(1, math.ceil(self.walk_speed / 2))

    def bounds(self) -> tuple[float, float] | None:
        """Positions where she is inside the window (the same ones AutoWalk uses)."""
        if self.current_window is None:
            return None

        return (
            self.current_window["left"],
            self.current_window["right"] - (self.character.width + self.SPRITE_PADDING)
        )

    def limits(self) -> tuple[float, float] | None:
        """Where she may stroll: the window minus a margin on each side."""
        bounds = self.bounds()
        if bounds is None:
            return None

        left, right = bounds[0] + self.MARGIN, bounds[1] - self.MARGIN

        if right <= left:
            return None  # Window too narrow to walk inside it.

        return left, right

    def _is_standing(self) -> bool:
        # On the ground when gravity has stopped moving her for a while.
        return (
            self.character.position["y"] == self.last_y
            and self.standing_frames >= self.STANDING_FRAMES
        )

    def _inside_window(self) -> bool:
        bounds = self.bounds()
        return bounds is not None and bounds[0] <= self.character.position["x"] <= bounds[1]

    def _on_requested(self, event):
        if self.active or self.character.is_busy() or self.character.has_focus:
            return

        if self.limits() is None or not self._inside_window() or not self._is_standing():
            return

        self.active = True
        self.character.is_doing_an_action = True
        self.remaining_frames = self._frames(*self.DURATION)
        self._new_segment()

    def _frames(self, low: float, high: float) -> int:
        return max(1, round(random.uniform(low, high) * self.fps))

    def _new_segment(self):
        self.direction = random.choice(self.DIRECTIONS)
        self.segment_frames = self._frames(*self.SEGMENT)

    def _update(self, event):
        if self.active:
            self._walk()

        y = self.character.position["y"]
        self.standing_frames = self.standing_frames + 1 if y == self.last_y else 0
        self.last_y = y

    def _walk(self):
        # Dragging (or anything else) took over the action lock.
        if not self.character.is_doing_an_action or self.character.is_dragging:
            self.active = False
            return

        # Right-click menu opened, or she started falling / climbing.
        if self.character.has_focus or self.character.position["y"] != self.last_y:
            self._stop()
            return

        limits = self.limits()

        # The window moved away from under her: let AutoWalk bring her back.
        if limits is None or not self._inside_window():
            self._stop()
            return

        self.remaining_frames -= 1
        if self.remaining_frames <= 0:
            self._stop()
            return

        self.segment_frames -= 1
        if self.segment_frames <= 0:
            self._new_segment()

        x = self.character.position["x"]
        new_x = x + self.direction * self.speed

        # Turn around at the margins. If she started inside a margin, she
        # can only move towards the middle of the window, never outwards.
        if self.direction < 0 and new_x <= limits[0]:
            new_x, self.direction = max(new_x, min(x, limits[0])), 1
        elif self.direction > 0 and new_x >= limits[1]:
            new_x, self.direction = min(new_x, max(x, limits[1])), -1

        self.character.position["x"] = new_x
        self._animate()

    def _animate(self):
        if self.direction > 0:
            self.character.change_animation("walk_right")
        elif self.direction < 0:
            self.character.change_animation("walk_left")
        else:
            self.character.change_animation("idle")

    def _on_interrupt(self, event):
        if self.active:
            self._stop()

    def _stop(self):
        self.active = False
        self.character.is_doing_an_action = False
        self.character.change_animation("idle")
