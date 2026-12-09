from utils import crash_report

with crash_report.guard():
    from core.events.event_bus import EventBus
    from core.config import Config
    from core.engine import Engine
    from systems.window_system import WindowSystem
    from utils.logger import Logger
    from world.world import World
    from objects.loaders.leek_loader import LeekLoader

    crash_report.install_tk_handler()

import os

class Main():
    def __init__(self) -> None:

        # World-wide components: one of each, shared by every character.
        self.bus = EventBus()
        self.config = Config(bus=self.bus)
        self.logger = Logger(bus=self.bus)
        self.engine = Engine(bus=self.bus)
        # Spawns the characters (each with its own systems) once the config is loaded.
        self.world = World(bus=self.bus, logger=self.logger)

        self.window_system = WindowSystem(bus=self.bus, pid=os.getpid(), app_has_focus=self.world.has_focus)

        # Objects
        #self.leek_loader = LeekLoader()

        #self.leek_loader.load()
        self.config.load()
        self.engine.start()

if __name__ == "__main__":
    with crash_report.guard():
        Main()
