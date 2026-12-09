import os

from world.entity import Entity
from core.character import Character
from render.animation import Animation
from render.asset_loader import AssetLoader
from render.renderer import Renderer
from render.sprite import Sprite
from actions.gravity import Gravity
from actions.auto_walk import AutoWalk
from actions.drag import DragSystem
from actions.walk_up import WalkUp
from actions.click_reaction import ClickReaction
from actions.eat_leek import EatLeek
from actions.random.start_random_action import RandomActions
from actions.random.random_walk import RandomWalk
from UI.context_menu import ContextMenu
from UI.speech_bubble import SpeechBubble


class CharacterEntity(Entity):
    """One character on the desktop with all of its systems."""

    kind = "character"

    def __init__(self, world, character_name: str | None = None) -> None:
        super().__init__(world)

        bus = self.bus

        # None follows the "selected_character" setting.
        self.character_name = character_name

        self.character = Character(bus=bus, pid=os.getpid())

        # Actions
        self.gravity = Gravity(bus=bus, character=self.character)
        self.auto_walk = AutoWalk(bus=bus, character=self.character)
        self.drag = DragSystem(bus=bus, character=self.character)
        self.walk_up = WalkUp(bus=bus, character=self.character)
        self.click_reaction = ClickReaction(bus=bus, character=self.character)
        self.random = RandomActions(bus=bus, character=self.character)
        self.random_walk = RandomWalk(bus=bus, character=self.character)
        self.eat_leek = EatLeek(bus=bus, character=self.character, objects=lambda: self.world.entities_of("object"))

        # Render
        self.asset_loader = AssetLoader(bus=bus, character_name=character_name)
        self.sprite = Sprite(bus=bus)
        self.animation = Animation(bus=bus, sprite=self.sprite, character=self.character)
        self.render = Renderer(bus=bus, character=self.character)

        # UI
        self.context_menu = ContextMenu(
            bus=bus,
            character=self.character,
            population=lambda: len(self.world.entities_of(self.kind))
        )
        self.speech_bubble = SpeechBubble(bus=bus, character=self.character)

    def destroy(self):
        super().destroy()

        self.eat_leek._give_up(stop=False)

        self.speech_bubble.hide()
        self.context_menu._close()
        self.render.destroy()
