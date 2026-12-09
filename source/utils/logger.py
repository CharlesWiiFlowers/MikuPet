"""
Logs System
"""

from pathlib import Path

from core.events.event_bus import EventBus
from core.events.event_types import EVENT_ERROR, EVENT_CONFIG_LOADED, EVENT_CONFIG_UPDATE, ENGINE_PRE_UPDATE, ENGINE_UPDATE, ENGINE_RENDER, WINDOW_STATE_UPDATED, EVENT_SPRITE_FRAME_CHANGED, EVENT_CHARACTER_ANIMATION_CHANGED
from core.events.events import Event
from core.file_system import FileSystem

class Logger():
    def __init__(self, bus:EventBus) -> None:
        self.bus = bus

        self.enable_engine_logs = False  # Flag to enable or disable engine logs

        self.debug = True

        self.bus.on_all(
            callback=self.write_log
        )

        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)

        self.log_dir = FileSystem.data()
        self.log_dir.mkdir(exist_ok=True)

        self.log_file = self.log_dir / "events.log"
        self.log_long_file = self.log_dir / "detailed_events.log"
    
    def attach(self, bus: EventBus):
        """Also log the events of another bus (e.g. one character's own bus)."""
        bus.on_all(callback=self.write_log)

    def write_log(self, event:Event):

        # TODO: Add a blacklist
        if not self.enable_engine_logs and event.event_type in [ENGINE_PRE_UPDATE, ENGINE_UPDATE, ENGINE_RENDER, WINDOW_STATE_UPDATED, EVENT_SPRITE_FRAME_CHANGED, EVENT_CHARACTER_ANIMATION_CHANGED]:
            return  # Skip logging for engine events if disabled

        with open(self.log_file, "a+", encoding="utf-8") as file:
            file.write(f"{event.timestamp} - {event.event_type} at {event.source.__class__.__name__}\n")

        if self.debug:
            with open(self.log_long_file, "a+", encoding="utf-8") as file:
                file.write(f"{event.timestamp} - {event.event_type} at {event.source.__class__.__name__} throws:\n\t{event.data}\n\n")

    def _load_config(self, event):
        self.debug = event.source.get("debug", self.debug)
