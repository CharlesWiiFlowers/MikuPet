"""
Something that lives in the World (a character, later objects like the leek).

Each entity has its own EventBus, so its systems keep the same event-driven
design they had when MikuPet had a single character, without hearing other
entities' clicks, drags or animations. World events are relayed down to it, and
the few requests the World handles are relayed up.
"""
from core.events.event_bus import EventBus
from core.events.event_types import (
    ENGINE_PRE_UPDATE,
    ENGINE_UPDATE,
    ENGINE_RENDER,
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    EVENT_CONFIG_CHANGE_REQUESTED,
    WINDOW_STATE_UPDATED,
    EVENT_ENTITY_SPAWNED,
    EVENT_ENTITY_DESPAWNED,
    EVENT_SPAWN_REQUESTED,
    EVENT_ACTION_REQUESTED_KILL,
    EVENT_ACTION_REQUESTED_KILL_ALL
)


class Entity:

    kind = "entity"

    # World bus -> entity bus
    RELAYED_DOWN = (
        ENGINE_PRE_UPDATE,
        ENGINE_UPDATE,
        ENGINE_RENDER,
        EVENT_CONFIG_LOADED,
        EVENT_CONFIG_UPDATE,
        WINDOW_STATE_UPDATED,
        EVENT_ENTITY_SPAWNED,
        EVENT_ENTITY_DESPAWNED
    )

    # Entity bus -> world bus
    RELAYED_UP = (
        EVENT_CONFIG_CHANGE_REQUESTED,
        EVENT_SPAWN_REQUESTED,
        EVENT_ACTION_REQUESTED_KILL_ALL
    )

    def __init__(self, world) -> None:
        self.world = world
        self.bus = EventBus()
        self.alive = True

        self._relays = []

        for event_name in self.RELAYED_DOWN:
            relay = self._relay_down(event_name)
            self.world.bus.on(event_name, relay)
            self._relays.append((event_name, relay))

        for event_name in self.RELAYED_UP:
            self.bus.on(event_name, self._relay_up)

        # Killing an entity only removes that entity.
        self.bus.on(EVENT_ACTION_REQUESTED_KILL, lambda event: self.world.despawn(self))

    def _relay_down(self, event_name: str):
        def relay(event):
            if self.alive:
                self.bus.emit(event_name, data=event.data, source=event.source)
        return relay

    def _relay_up(self, event):
        if self.alive:
            self.world.bus.emit(event.event_type, data=event.data, source=event.source)

    def destroy(self):
        """Called by the World on despawn: stop hearing world events and close windows."""
        self.alive = False

        for event_name, relay in self._relays:
            self.world.bus.off(event_name, relay)

        self._relays = []
