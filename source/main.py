from utils import crash_report

with crash_report.guard():
    from core.events.event_bus import EventBus
    from core.character import Character
    from core.config import Config
    from core.engine import Engine
    from render.animation import Animation
    from render.asset_loader import AssetLoader
    from render.renderer import Renderer
    from render.sprite import Sprite
    from systems.window_system import WindowSystem
    from actions.gravity import Gravity
    from actions.auto_walk import AutoWalk
    from actions.drag import DragSystem
    from actions.walk_up import WalkUp
    from actions.click_reaction import ClickReaction
    from actions.random.start_random_action import RandomActions
    from actions.random.random_walk import RandomWalk
    from utils.logger import Logger
    from UI.context_menu import ContextMenu
    from UI.speech_bubble import SpeechBubble
    from objects.loaders.leek_loader import LeekLoader

    crash_report.install_tk_handler()

import os

class Main():
    def __init__(self) -> None:

        # Initialize core components
        self.bus = EventBus()
        self.character = Character(bus=self.bus, pid=os.getpid())
        self.config = Config(bus=self.bus)
        self.logger = Logger(bus=self.bus)
        self.engine = Engine(bus=self.bus)

        # Initialize systems
        self.window_system = WindowSystem(bus=self.bus, character=self.character)

        # Initialize actions
        self.gravity = Gravity(bus=self.bus, character=self.character)
        self.auto_walk = AutoWalk(bus=self.bus, character=self.character)
        self.drag = DragSystem(bus=self.bus, character=self.character)
        self.walk_up = WalkUp(bus=self.bus, character=self.character)
        self.click_reaction = ClickReaction(bus=self.bus, character=self.character)
        self.random = RandomActions(bus=self.bus, character=self.character)
        self.random_walk = RandomWalk(bus=self.bus, character=self.character)

        # Initialize Render
        self.asset_loader = AssetLoader(bus=self.bus)
        self.sprite = Sprite(bus=self.bus)
        self.animation = Animation(bus=self.bus, sprite=self.sprite, character=self.character)
        self.render = Renderer(bus=self.bus, character=self.character)

        # Initialize UI
        self.context_menu = ContextMenu(bus=self.bus, character=self.character)
        self.speech_bubble = SpeechBubble(bus=self.bus, character=self.character)

        # Objects
        #self.leek_loader = LeekLoader()

        #self.leek_loader.load()
        self.config.load()
        self.engine.start()

if __name__ == "__main__":
    with crash_report.guard():
        Main()
