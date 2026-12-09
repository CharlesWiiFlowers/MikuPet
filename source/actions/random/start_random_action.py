import random

from core.events.event_bus import EventBus
from core.events.event_types import ENGINE_PRE_UPDATE, ENGINE_UPDATE, EVENT_CONFIG_LOADED, EVENT_CONFIG_UPDATE, EVENT_RANDOM_WALK_REQUESTED
from core.character import Character


class RandomActions:
    def __init__(self, bus: EventBus, character: Character) -> None:
        self.bus = bus
        self.character = character
        self.config = {}

        self.elapsed_frames = 0

        self.next_action = None

        self.bus.on(
            ENGINE_PRE_UPDATE,
            self._verify
        )

        self.bus.on(
            ENGINE_UPDATE,
            self._update
        )

        self.bus.on(
            EVENT_CONFIG_LOADED,
            callback=self._load_config
        )

        self.bus.on(
            EVENT_CONFIG_UPDATE,
            callback=self._update_config
        )

    def _load_config(self, event):
        self.config = event.source

        self.fps = self.config["fps"]

        # Keep running countdowns when settings change, so an update doesn't trigger an action instantly.
        previous_actions = getattr(self, "actions", {})
        previous_objects = getattr(self, "objects", {})

        self.actions = {
            # [{min time, max time}, seconds to next action]
            "sneeze": self._timer(self.config["random_actions"]["sneeze"], previous_actions.get("sneeze")),
            "walk": self._timer(self.config["random_actions"]["walk"], previous_actions.get("walk"))
        }

        self.objects = {
            "leek": self._timer(self.config["random_objects_spawn"]["leek"], previous_objects.get("leek")) # [{min time, max time}, seconds to next spawn]
        }

    @staticmethod
    def _timer(settings: dict, previous: list | None) -> list:
        remaining = 0 if previous is None else min(previous[1], settings["max"])
        return [settings, remaining]

    def _update_config(self, event):
            self._load_config(event=event)

    def _verify(self, event):
        self.elapsed_frames += 1

        self.next_action = None

        ready = [
            name for name, action in self.actions.items()
            if action[0].get("enabled", True) and action[1] <= 0
        ]

        # Only one action at a time; the others wait until Miku is free again.
        if ready and self.character.can_start_action():
            self.next_action = random.choice(ready)
            action = self.actions[self.next_action]
            action[1] = random.randint(action[0]["min"], action[0]["max"])

        for x, _ in self.objects.items():
             spawn = self.objects[x]
             if spawn[1] <= 0:
                 # TODO: Spawn Object
                 spawn[1] = random.randint(spawn[0]["min"], spawn[0]["max"])


        # A second has passed
        if (self.elapsed_frames % self.fps) == 0:
            for x, _ in self.actions.items():
                action = self.actions[x]
                if action[0].get("enabled", True):
                    action[1] -= 1

        if self.elapsed_frames > 100000 and (self.elapsed_frames % self.fps) == 0: self.elapsed_frames = 0 # To avoid large numbers

    def _update(self, event):
        if self.next_action is not None:
             self._start_random_action(action=self.next_action)

    def _start_random_action(self, action: str):
        if self.character.is_busy(): return

        if action == "walk":
            self.bus.emit(EVENT_RANDOM_WALK_REQUESTED, source=self.character)

            # She couldn't walk here (falling, narrow window...): keep the walk pending.
            if not self.character.is_doing_an_action:
                self.actions["walk"][1] = 0
            return

        self.character.is_doing_an_action = True
        self.character.change_animation(action)