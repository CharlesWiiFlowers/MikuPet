"""
The desktop MikuPet lives on: it spawns and removes entities (characters, and
later objects) and keeps them in one place, so that entities can find each
other once they start interacting.
"""
import tkinter as tk

from core.events.event_bus import EventBus
from core.events.event_types import (
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    WINDOW_STATE_UPDATED,
    EVENT_SPAWN_REQUESTED,
    EVENT_ENTITY_SPAWNED,
    EVENT_ENTITY_DESPAWNED,
    EVENT_ACTION_REQUESTED_KILL,
    EVENT_ACTION_REQUESTED_KILL_ALL,
    EVENT_ERROR
)
from world.entity import Entity
from world.object_spawner import ObjectSpawner


class World:

    MAX_CHARACTERS = 10
    STARTUP_SPACING = 120  # px between the characters spawned at startup

    def __init__(self, bus: EventBus, logger=None) -> None:
        self.bus = bus
        self.logger = logger

        self.entities: list[Entity] = []

        self.config = None
        self.window_state = None
        self.started = False

        # Every entity window is a Toplevel of this hidden root.
        self.root = tk._default_root or tk.Tk()
        self.root.withdraw()

        self.bus.on(EVENT_CONFIG_LOADED, self._on_config_loaded)
        self.bus.on(EVENT_CONFIG_UPDATE, self._on_config_updated)
        self.bus.on(WINDOW_STATE_UPDATED, self._on_window_state)
        self.bus.on(EVENT_SPAWN_REQUESTED, self._on_spawn_requested)
        self.bus.on(EVENT_ACTION_REQUESTED_KILL_ALL, lambda event: self.despawn_all())

        self.object_spawner = ObjectSpawner(bus=self.bus, world=self)

    def has_focus(self) -> bool:
        """True while one of MikuPet's windows (a character or its menu) has the focus."""
        return any(
            entity.character.has_focus or entity.context_menu.window is not None
            for entity in self.entities_of("character")
        )

    def entities_of(self, kind: str) -> list[Entity]:
        return [entity for entity in self.entities if entity.kind == kind]

    def entities_of_name(self, name: str) -> list[Entity]:
        return [entity for entity in self.entities if getattr(entity, "name", None) == name]

    def spawn_leek(self, position: dict):
        from world.object_entity import LeekEntity

        return self._add(LeekEntity(world=self, position=position))

    def spawn_character(self, character_name: str | None = None, position: dict | None = None):
        from world.character_entity import CharacterEntity

        if len(self.entities_of(CharacterEntity.kind)) >= self.MAX_CHARACTERS:
            self.bus.emit(EVENT_ERROR, source=self, data={"error": f"At most {self.MAX_CHARACTERS} characters can be spawned."})
            return None

        entity = CharacterEntity(world=self, character_name=character_name)

        if position is not None:
            entity.character.position = {"x": float(position["x"]), "y": float(position["y"])}

        return self._add(entity)

    def _add(self, entity: Entity) -> Entity:
        self.entities.append(entity)

        # Bring the newcomer up to date with what the World already knows.
        if self.config is not None:
            entity.bus.emit(EVENT_CONFIG_LOADED, source=self.config)

        if self.window_state is not None:
            entity.bus.emit(WINDOW_STATE_UPDATED, data=self.window_state, source=self)

        if self.logger is not None:
            self.logger.attach(entity.bus)

        self.bus.emit(EVENT_ENTITY_SPAWNED, source=self, data=entity)

        return entity

    def despawn(self, entity: Entity):
        if entity not in self.entities:
            return

        self.entities.remove(entity)
        entity.destroy()

        self.bus.emit(EVENT_ENTITY_DESPAWNED, source=self, data=entity)

        # The last character is gone: close MikuPet.
        if entity.kind == "character" and not self.entities_of("character"):
            self.bus.emit(EVENT_ACTION_REQUESTED_KILL, source=self)

    def despawn_all(self):
        for entity in list(self.entities):
            self.despawn(entity)

    def _on_config_loaded(self, event):
        self.config = event.source

        if self.started:
            return

        self.started = True

        count = self.config.get_value("startup_characters", 1)

        for i in range(count):
            self.spawn_character(position={"x": i * self.STARTUP_SPACING, "y": 0})

    def _on_config_updated(self, event):
        self.config = event.source

    def _on_window_state(self, event):
        self.window_state = event.data

    def _on_spawn_requested(self, event):
        data = event.data if isinstance(event.data, dict) else {}

        position = None
        if "x" in data and "y" in data:
            position = {"x": data["x"], "y": data["y"]}

        self.spawn_character(character_name=data.get("character"), position=position)
