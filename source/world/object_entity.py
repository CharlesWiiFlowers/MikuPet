import time

from core.events.event_types import ENGINE_UPDATE, WINDOW_STATE_UPDATED
from objects.leek import Leek
from objects.loaders.leek_loader import LeekLoader
from render.object_renderer import ObjectRenderer
from world.entity import Entity


class LeekEntity(Entity):
    """A leek that falls to the bottom of the active window until a character eats it."""

    kind = "object"
    name = "leek"

    LIFETIME = 120  # s; an uneaten, unclaimed leek disappears after this

    def __init__(self, world, position: dict) -> None:
        super().__init__(world)

        image = LeekLoader.load()

        self.leek = Leek()
        self.leek.width = image.width()
        self.leek.height = image.height()
        self.leek.position = {"x": float(position["x"]), "y": float(position["y"])}

        self.window = None
        self.spawned_at = time.monotonic()

        self.render = ObjectRenderer(bus=self.bus, obj=self.leek, image=image)

        self.bus.on(WINDOW_STATE_UPDATED, self._on_window_state)
        self.bus.on(ENGINE_UPDATE, self._update)

    def _on_window_state(self, event):
        self.window = event.data

    def _update(self, event):
        self.leek.update(self.window)

        if self.leek.claimed_by is None and time.monotonic() - self.spawned_at > self.LIFETIME:
            self.world.despawn(self)

    def destroy(self):
        super().destroy()
        self.render.destroy()
