from core.character import Character
from core.events.event_bus import EventBus
from core.events.event_types import (
    ENGINE_UPDATE,
    EVENT_ASSET_LOADED,
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    EVENT_ENTITY_SPAWNED,
    EVENT_ENTITY_DESPAWNED,
    EVENT_ACTION_INTERRUPT_REQUESTED,
    WINDOW_STATE_UPDATED
)


class EatLeek:
    """
    When a leek falls, the character is surprised ("surprise" animation), walks
    to it once it lands on her ground, and eats it ("eat" animation).

    Each character decides on its own; a leek is only claimed by one of them.
    The leeks are found through `objects`, a callable returning the World's
    objects, so this needs no reference to other characters.
    """

    SURPRISE = "surprise"
    EAT = "eat"

    STANDING_FRAMES = 10  # frames without moving vertically before she counts as standing

    def __init__(self, bus: EventBus, character: Character, objects) -> None:
        self.bus = bus
        self.character = character
        self.objects = objects

        self.walk_speed = 5
        self.window = None
        self.animations = set()

        self.target = None  # the leek entity she is walking to

        self.last_y = None
        self.standing_frames = 0

        self.bus.on(ENGINE_UPDATE, self._update)
        self.bus.on(EVENT_ASSET_LOADED, self._on_assets_loaded)
        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)
        self.bus.on(WINDOW_STATE_UPDATED, self._on_window_state)
        self.bus.on(EVENT_ENTITY_SPAWNED, self._on_spawned)
        self.bus.on(EVENT_ENTITY_DESPAWNED, self._on_despawned)

    def _load_config(self, event):
        self.walk_speed = event.source.get_value("movement.walk_speed", self.walk_speed)

    def _on_assets_loaded(self, event):
        self.animations = set(event.data) if isinstance(event.data, dict) else set()

        # The new pack may not have the animation she is playing.
        if self.character.animation_name in (self.SURPRISE, self.EAT) and self.character.animation_name not in self.animations:
            self.character.is_doing_an_action = False
            self.character.change_animation("idle")

    def _on_window_state(self, event):
        self.window = event.data
        self.standing_frames = 0

    @staticmethod
    def _is_leek(entity) -> bool:
        return getattr(entity, "name", None) == "leek"

    def _is_free(self) -> bool:
        return not (
            self.character.is_doing_an_action
            or self.character.is_dragging
            or self.character.has_focus
            or self.character.is_talking
        )

    def _on_spawned(self, event):
        if not self._is_leek(event.data) or self.target is not None:
            return

        if self.character.is_dragging or self.character.has_focus or self.SURPRISE not in self.animations:
            return

        # A stroll can be cut short; a sneeze or a reaction can't, so she misses the surprise.
        self.bus.emit(EVENT_ACTION_INTERRUPT_REQUESTED, source=self)

        if self._is_free():
            self.character.is_doing_an_action = True
            self.character.change_animation(self.SURPRISE)

    def _on_despawned(self, event):
        if event.data is self.target:
            self._give_up()

    def _update(self, event):
        y = self.character.position["y"]
        self.standing_frames = self.standing_frames + 1 if y == self.last_y else 0
        self.last_y = y

        if self.target is not None:
            self._walk()
        elif self._is_free() and self.standing_frames >= self.STANDING_FRAMES:
            self._find_leek()

    def _reachable(self, entity) -> bool:
        """The leek lies on the same ground she is standing on."""
        return entity.alive and entity.leek.is_on_ground_of(self.window)

    def _find_leek(self):
        leeks = [
            entity for entity in self.objects()
            if self._is_leek(entity) and entity.leek.claimed_by is None and self._reachable(entity)
        ]

        if not leeks:
            return

        center = self._center()
        self.target = min(leeks, key=lambda entity: abs(entity.leek.center_x - center))
        self.target.leek.claimed_by = self.character
        self.character.is_doing_an_action = True

    def _destination(self) -> float:
        """Where she stands to eat: centered on the leek, but never past AutoWalk's window limits."""
        x = self.target.leek.center_x - self.character.width / 2
        right_limit = self.window["right"] - (self.character.width + 8)
        return max(self.window["left"], min(x, right_limit))

    def _center(self) -> float:
        return self.character.position["x"] + self.character.width / 2

    def _walk(self):
        # Dragging already resets her animation and action.
        if self.character.is_dragging:
            self._give_up(stop=False)
            return

        if self.character.has_focus or self.standing_frames == 0 or not self._reachable(self.target):
            self._give_up()
            return

        distance = self._destination() - self.character.position["x"]

        if abs(distance) <= self.walk_speed:
            self.character.position["x"] += distance
            self._eat()
            return

        direction = 1 if distance > 0 else -1
        self.character.position["x"] += direction * self.walk_speed
        self.character.change_animation("walk_right" if direction > 0 else "walk_left")

    def _eat(self):
        leek = self.target
        self.target = None

        leek.world.despawn(leek)

        if self.EAT in self.animations:
            # Animation returns her to idle and frees her when the loops end.
            self.character.change_animation(self.EAT)
        else:
            self.character.change_animation("idle")
            self.character.is_doing_an_action = False

    def _give_up(self, stop=True):
        if self.target is None:
            return

        if self.target.leek.claimed_by is self.character:
            self.target.leek.claimed_by = None

        self.target = None

        if stop:
            self.character.is_doing_an_action = False
            self.character.change_animation("idle")
