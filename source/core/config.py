"""
General settings for MikuPet. This file is used to store user preferences and configurations.

User settings are persisted in ``data/config.json``. ``SETTINGS`` describes every
validated value: its type, allowed range and, when it has a ``category``, how it is
shown in the right-click settings panel.
"""
from core.events.event_types import EVENT_CONFIG_LOADED, EVENT_ERROR, EVENT_CONFIG_UPDATE, EVENT_CONFIG_CHANGE_REQUESTED
from core.events.event_bus import EventBus
from core.file_system import FileSystem
from pathlib import Path
import copy
import json
import os


class Config:

    DEFAULT_CONFIG = {
        "selected_character": "miku",
        "startup_characters": 1,
        "debug": True,
        "fps": 60,
        "always_on_top": True,
        "movement": {
            "walk_speed": 5,
            "climb_speed": 5,
            "gravity": 10
        },
        "random_actions": {
            "sneeze": {
                "enabled": True,
                "min": 10,
                "max": 90
            },
            "walk": {
                "enabled": True,
                "min": 15,
                "max": 60
            }
        },
        "speech_bubbles": {
            "enabled": True,
            "min": 30,
            "max": 120
        },
        "random_objects_spawn": {
            "leek": {
                "enabled": True,
                "min": 20,
                "max": 200      
            }
        }
    }

    CATEGORIES = ("General", "Rendering", "Behavior")

    # Entries without a category are validated but not shown in the settings panel.
    SETTINGS = (
        {"key": "selected_character", "type": "choice", "category": "General", "label": "Character"},
        {"key": "startup_characters", "type": "int", "min": 1, "max": 10, "category": "General", "label": "Characters at startup"},
        {"key": "debug", "type": "bool"},
        {"key": "fps", "type": "int", "min": 10, "max": 144, "category": "Rendering", "label": "Frame rate (FPS)"},
        {"key": "always_on_top", "type": "bool", "category": "Rendering", "label": "Always on top"},
        {"key": "movement.walk_speed", "type": "int", "min": 1, "max": 30, "category": "Behavior", "label": "Walk speed"},
        {"key": "movement.climb_speed", "type": "int", "min": 1, "max": 30, "category": "Behavior", "label": "Climb speed"},
        {"key": "movement.gravity", "type": "int", "min": 1, "max": 50, "category": "Behavior", "label": "Fall speed"},
        {"key": "random_actions.sneeze.enabled", "type": "bool", "category": "Behavior", "label": "Random sneezes"},
        {"key": "random_actions.sneeze.min", "type": "int", "min": 1, "max": 3600, "category": "Behavior", "label": "Sneeze min. interval (s)"},
        {"key": "random_actions.sneeze.max", "type": "int", "min": 1, "max": 3600, "category": "Behavior", "label": "Sneeze max. interval (s)"},
        {"key": "random_actions.walk.enabled", "type": "bool", "category": "Behavior", "label": "Random walks"},
        {"key": "random_actions.walk.min", "type": "int", "min": 1, "max": 3600, "category": "Behavior", "label": "Walk min. interval (s)"},
        {"key": "random_actions.walk.max", "type": "int", "min": 1, "max": 3600, "category": "Behavior", "label": "Walk max. interval (s)"},
        {"key": "random_objects_spawn.leek.enabled", "type": "bool", "category": "Behavior", "label": "Falling leeks"},
        {"key": "random_objects_spawn.leek.min", "type": "int", "min": 5, "max": 3600, "category": "Behavior", "label": "Leek min. interval (s)"},
        {"key": "random_objects_spawn.leek.max", "type": "int", "min": 5, "max": 3600, "category": "Behavior", "label": "Leek max. interval (s)"},
        {"key": "speech_bubbles.enabled", "type": "bool", "category": "Behavior", "label": "Random phrases"},
        {"key": "speech_bubbles.min", "type": "int", "min": 5, "max": 3600, "category": "Behavior", "label": "Phrase min. interval (s)"},
        {"key": "speech_bubbles.max", "type": "int", "min": 5, "max": 3600, "category": "Behavior", "label": "Phrase max. interval (s)"},
    )

    # (min key, max key) pairs that must satisfy min <= max.
    RANGES = (
        ("random_actions.sneeze.min", "random_actions.sneeze.max"),
        ("random_actions.walk.min", "random_actions.walk.max"),
        ("speech_bubbles.min", "speech_bubbles.max"),
        ("random_objects_spawn.leek.min", "random_objects_spawn.leek.max"),
    )

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus

        self.project_root = Path(__file__).resolve().parent.parent.parent

        self.config_dir = FileSystem.data()
        self.config_dir.mkdir(exist_ok=True)

        self.config_file = self.config_dir / "config.json"

        if not self.config_file.exists():
            self.data = copy.deepcopy(self.DEFAULT_CONFIG)
            self.save()
        else:
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    self.data = json.load(f)

                if not isinstance(self.data, dict):
                    raise ValueError("Config root must be a JSON object.")

            except (json.JSONDecodeError, OSError, ValueError):
                self.data = copy.deepcopy(self.DEFAULT_CONFIG)
                self.save()

                self.bus.emit(
                    event_name=EVENT_ERROR,
                    source=self,
                    data={"error": "Failed to load config. Using default settings."}
                )

        self._migrate_config()
        self._validate_config()

        self.bus.on(
            EVENT_CONFIG_CHANGE_REQUESTED,
            self._on_change_requested
        )

    def save(self):
        # Write to a temporary file first so a failed write never truncates the config.
        tmp_file = self.config_file.with_suffix(".json.tmp")

        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=4)
            os.replace(tmp_file, self.config_file)
        except OSError as e:
            self.bus.emit(
                event_name=EVENT_ERROR,
                source=self,
                data={"error": f"Failed to save config: {e}"}
            )

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value

    def load(self):
        self.bus.emit(
            event_name=EVENT_CONFIG_LOADED,
            source=self
        )

    def get_value(self, path: str, default=None):
        """Read a value using a dotted path, e.g. ``movement.walk_speed``."""
        node = self.data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set_value(self, path: str, value) -> bool:
        """Validate, store and persist a setting, then notify listeners.

        Returns False when the value is rejected.
        """
        setting = self.get_setting(path)

        if setting is None:
            self._emit_error(f"Unknown setting: {path}")
            return False

        ok, value = self._coerce(setting, value)

        if not ok:
            self._emit_error(f"Invalid value for {path}: {value!r}")
            return False

        changed = self.get_value(path) != value
        self._write(path, value)
        changed = self._enforce_ranges(changed_key=path) or changed

        if not changed:
            return True

        self.save()

        self.bus.emit(
            event_name=EVENT_CONFIG_UPDATE,
            source=self,
            data={"key": path, "value": value}
        )

        return True

    def get_setting(self, path: str):
        for setting in self.SETTINGS:
            if setting["key"] == path:
                return setting
        return None

    def choices(self, path: str) -> list:
        if path == "selected_character":
            return self.available_characters()
        return []

    @staticmethod
    def available_characters() -> list:
        characters_dir = FileSystem.assets("characters")

        if not characters_dir.is_dir():
            return []

        return sorted(
            folder.name for folder in characters_dir.iterdir()
            if (folder / "character.json").is_file()
        )

    def _on_change_requested(self, event):
        if not isinstance(event.data, dict) or "key" not in event.data:
            return

        self.set_value(event.data["key"], event.data.get("value"))

    def _coerce(self, setting: dict, value):
        kind = setting["type"]

        if kind == "bool":
            if isinstance(value, bool):
                return True, value
            if isinstance(value, int) and value in (0, 1):
                return True, bool(value)
            return False, value

        if kind == "int":
            if isinstance(value, bool):
                return False, value
            try:
                number = int(float(value))
            except (TypeError, ValueError, OverflowError):
                return False, value
            return True, max(setting["min"], min(setting["max"], number))

        if kind == "choice":
            options = self.choices(setting["key"])
            if value in options:
                return True, value
            return False, value

        return False, value

    def _write(self, path: str, value):
        parts = path.split(".")
        node = self.data
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict):
                node[part] = {}
            node = node[part]
        node[parts[-1]] = value

    def _default(self, path: str):
        node = self.DEFAULT_CONFIG
        for part in path.split("."):
            node = node[part]
        return copy.deepcopy(node)

    def _enforce_ranges(self, changed_key: str | None = None) -> bool:
        modified = False

        for min_key, max_key in self.RANGES:
            low, high = self.get_value(min_key), self.get_value(max_key)

            if low <= high:
                continue

            if changed_key == max_key:
                self._write(min_key, high)
            else:
                self._write(max_key, low)

            modified = True

        return modified

    def _validate_config(self):
        invalid = []

        for setting in self.SETTINGS:
            path = setting["key"]
            ok, value = self._coerce(setting, self.get_value(path))

            if not ok:
                value = self._default(path)

            if value != self.get_value(path):
                self._write(path, value)
                invalid.append(path)

        modified = self._enforce_ranges() or bool(invalid)

        if modified:
            self.save()

        if invalid:
            self._emit_error(f"Invalid config values replaced: {', '.join(invalid)}")

    def _migrate_config(self):
        if self._merge_defaults(self.data, self.DEFAULT_CONFIG):
            self.save()

    @classmethod
    def _merge_defaults(cls, data: dict, defaults: dict) -> bool:
        modified = False
        for key, value in defaults.items():
            if key not in data:
                data[key] = copy.deepcopy(value)
                modified = True
            elif isinstance(value, dict):
                if not isinstance(data[key], dict):
                    data[key] = copy.deepcopy(value)
                    modified = True
                else:
                    modified = cls._merge_defaults(data[key], value) or modified
        return modified

    def _emit_error(self, message: str):
        self.bus.emit(
            event_name=EVENT_ERROR,
            source=self,
            data={"error": message}
        )

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):

        if self.data.get(key) == value:
            return  # No change, do not emit event

        self.data[key] = value

        self.save()

        self.bus.emit(
            event_name=EVENT_CONFIG_UPDATE,
            source=self
        )
