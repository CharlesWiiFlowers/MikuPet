import random

from core.events.event_bus import EventBus
from core.events.event_types import ENGINE_UPDATE, EVENT_CONFIG_LOADED, EVENT_CONFIG_UPDATE


class ObjectSpawner:
    """
    Drops objects into the World at random intervals (the "random_objects_spawn"
    settings). Today only leeks: one falls from the top of the active window,
    and there is never more than one leek per character.
    """

    MARGIN = 20  # px from the window's left and right edges

    def __init__(self, bus: EventBus, world) -> None:
        self.bus = bus
        self.world = world

        self.settings = None
        self.fps = 60
        self.frames = 0
        self.remaining = None  # seconds to the next leek

        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)
        self.bus.on(ENGINE_UPDATE, self._update)

    def _load_config(self, event):
        self.settings = event.source.get_value("random_objects_spawn.leek")
        self.fps = event.source.get_value("fps", self.fps)

        if self.remaining is None:
            self._schedule()
        else:
            # Keep the countdown, so changing a setting doesn't drop a leek instantly.
            self.remaining = min(self.remaining, self.settings["max"])

    def _schedule(self):
        self.remaining = random.randint(self.settings["min"], self.settings["max"])

    def _update(self, event):
        if self.settings is None or not self.settings.get("enabled", True):
            return

        self.frames += 1
        if self.frames < self.fps:
            return

        self.frames = 0
        self.remaining -= 1

        if self.remaining > 0:
            return

        # Not now (no window, or every character already has a leek): try again in a second.
        if self.spawn_leek() is not None:
            self._schedule()

    def spawn_leek(self):
        window = self.world.window_state

        if window is None:
            return None

        if len(self.world.entities_of_name("leek")) >= len(self.world.entities_of("character")):
            return None

        from objects.loaders.leek_loader import LeekLoader
        width = LeekLoader.load().width()

        left = window["left"] + self.MARGIN
        right = window["right"] - self.MARGIN - width

        if right < left:
            return None

        return self.world.spawn_leek({"x": random.randint(int(left), int(right)), "y": window["top"]})
