import copy
import json
import unittest
from unittest import mock

from helpers import TempRootTestCase

from core.config import Config
from core.events.event_types import EVENT_CONFIG_UPDATE, EVENT_ERROR, EVENT_CONFIG_CHANGE_REQUESTED


class ConfigDefaultsTest(TempRootTestCase):

    def test_creates_file_with_defaults(self):
        original = copy.deepcopy(Config.DEFAULT_CONFIG)

        config = Config(bus=self.bus)

        stored = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(stored, Config.DEFAULT_CONFIG)
        self.assertEqual(config.data, Config.DEFAULT_CONFIG)
        self.assertEqual(Config.DEFAULT_CONFIG, original)

    def test_pre_existing_defaults_unchanged(self):
        config = Config(bus=self.bus)

        self.assertEqual(config["selected_character"], "miku")
        self.assertIs(config["debug"], True)
        self.assertEqual(config["fps"], 60)
        self.assertEqual(config.get_value("random_actions.sneeze.min"), 10)
        self.assertEqual(config.get_value("random_actions.sneeze.max"), 90)
        self.assertEqual(config.get_value("random_objects_spawn.leek"), {"enabled": True, "min": 20, "max": 200})

    def test_new_defaults_match_previous_hardcoded_values(self):
        config = Config(bus=self.bus)

        self.assertEqual(config.get_value("movement.walk_speed"), 5)
        self.assertEqual(config.get_value("movement.climb_speed"), 5)
        self.assertEqual(config.get_value("movement.gravity"), 10)
        self.assertIs(config.get_value("always_on_top"), True)
        self.assertIs(config.get_value("random_actions.sneeze.enabled"), True)

    def test_mutating_config_does_not_touch_defaults(self):
        config = Config(bus=self.bus)
        config.set_value("random_actions.sneeze.min", 30)

        self.assertEqual(Config.DEFAULT_CONFIG["random_actions"]["sneeze"]["min"], 10)

    def test_every_setting_has_a_default_and_valid_metadata(self):
        config = Config(bus=self.bus)

        for setting in Config.SETTINGS:
            ok, value = config._coerce(setting, config._default(setting["key"]))
            self.assertTrue(ok, setting["key"])
            if "category" in setting:
                self.assertIn(setting["category"], Config.CATEGORIES)
                self.assertTrue(setting["label"])


class ConfigLoadingTest(TempRootTestCase):

    def test_corrupted_json_falls_back_to_defaults(self):
        self.write_config("{ not json")

        config = Config(bus=self.bus)

        self.assertEqual(config.data, Config.DEFAULT_CONFIG)
        self.assertEqual(json.loads(self.config_file.read_text(encoding="utf-8")), Config.DEFAULT_CONFIG)

    def test_non_object_root_falls_back_to_defaults(self):
        self.write_config("[1, 2, 3]")

        config = Config(bus=self.bus)

        self.assertEqual(config.data, Config.DEFAULT_CONFIG)

    def test_invalid_values_are_replaced_or_clamped(self):
        self.write_config(json.dumps({
            "selected_character": "does-not-exist",
            "debug": "yes",
            "fps": "fast",
            "always_on_top": 3,
            "movement": {"walk_speed": -4, "climb_speed": 1000, "gravity": None},
            "random_actions": {"sneeze": {"enabled": "no", "min": 5000, "max": "x"}},
        }))

        config = Config(bus=self.bus)

        self.assertEqual(config["selected_character"], "miku")
        self.assertIs(config["debug"], True)
        self.assertEqual(config["fps"], 60)
        self.assertIs(config["always_on_top"], True)
        self.assertEqual(config.get_value("movement.walk_speed"), 1)
        self.assertEqual(config.get_value("movement.climb_speed"), 30)
        self.assertEqual(config.get_value("movement.gravity"), 10)
        self.assertIs(config.get_value("random_actions.sneeze.enabled"), True)
        self.assertEqual(config.get_value("random_actions.sneeze.min"), 3600)
        self.assertEqual(config.get_value("random_actions.sneeze.max"), 3600)

        stored = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertEqual(stored["movement"]["walk_speed"], 1)

    def test_old_config_is_migrated_without_losing_user_values(self):
        self.write_config(json.dumps({
            "selected_character": "miku",
            "debug": False,
            "fps": 30,
            "random_actions": {"sneeze": {"min": 20, "max": 40}},
            "random_objects_spawn": {"leek": {"min": 20, "max": 200}},
        }))

        config = Config(bus=self.bus)

        self.assertIs(config["debug"], False)
        self.assertEqual(config["fps"], 30)
        self.assertEqual(config.get_value("random_actions.sneeze.min"), 20)
        self.assertEqual(config.get_value("random_actions.sneeze.max"), 40)
        self.assertIs(config.get_value("random_actions.sneeze.enabled"), True)
        self.assertEqual(config.get_value("movement.walk_speed"), 5)

        stored = json.loads(self.config_file.read_text(encoding="utf-8"))
        self.assertIn("movement", stored)
        self.assertIn("enabled", stored["random_actions"]["sneeze"])

    def test_nested_section_with_wrong_type_is_reset(self):
        self.write_config(json.dumps({"movement": 7}))

        config = Config(bus=self.bus)

        self.assertEqual(config["movement"], Config.DEFAULT_CONFIG["movement"])


class ConfigSetValueTest(TempRootTestCase):

    def test_set_value_persists_across_restarts(self):
        config = Config(bus=self.bus)
        self.assertTrue(config.set_value("movement.walk_speed", 12))
        self.assertTrue(config.set_value("always_on_top", False))
        self.assertTrue(config.set_value("fps", "30"))

        restarted = Config(bus=self.bus)

        self.assertEqual(restarted.get_value("movement.walk_speed"), 12)
        self.assertIs(restarted.get_value("always_on_top"), False)
        self.assertEqual(restarted["fps"], 30)

    def test_set_value_emits_update_with_key(self):
        config = Config(bus=self.bus)
        self.bus.on(EVENT_CONFIG_UPDATE, lambda event: None)

        config.set_value("movement.gravity", 20)

        updates = self.emitted(EVENT_CONFIG_UPDATE)
        self.assertEqual(len(updates), 1)
        self.assertIs(updates[0].source, config)
        self.assertEqual(updates[0].data, {"key": "movement.gravity", "value": 20})

    def test_unchanged_value_does_not_emit(self):
        config = Config(bus=self.bus)
        self.bus.on(EVENT_CONFIG_UPDATE, lambda event: None)

        config.set_value("fps", 60)

        self.assertEqual(self.emitted(EVENT_CONFIG_UPDATE), [])

    def test_out_of_range_values_are_clamped(self):
        config = Config(bus=self.bus)

        config.set_value("fps", 1)
        self.assertEqual(config["fps"], 10)

        config.set_value("fps", 10_000)
        self.assertEqual(config["fps"], 144)

    def test_invalid_values_are_rejected(self):
        config = Config(bus=self.bus)
        self.bus.on(EVENT_ERROR, lambda event: None)

        self.assertFalse(config.set_value("fps", "abc"))
        self.assertFalse(config.set_value("fps", True))
        self.assertFalse(config.set_value("always_on_top", "maybe"))
        self.assertFalse(config.set_value("selected_character", "nobody"))
        self.assertFalse(config.set_value("unknown.key", 1))

        self.assertEqual(config["fps"], 60)
        self.assertIs(config["always_on_top"], True)
        self.assertEqual(config["selected_character"], "miku")
        self.assertEqual(len(self.emitted(EVENT_ERROR)), 5)

    def test_min_max_pairs_stay_consistent(self):
        config = Config(bus=self.bus)

        config.set_value("random_actions.sneeze.min", 120)
        self.assertEqual(config.get_value("random_actions.sneeze.max"), 120)

        config.set_value("random_actions.sneeze.max", 50)
        self.assertEqual(config.get_value("random_actions.sneeze.min"), 50)
        self.assertEqual(config.get_value("random_actions.sneeze.max"), 50)

    def test_change_request_event_updates_config(self):
        config = Config(bus=self.bus)

        self.bus.emit(
            EVENT_CONFIG_CHANGE_REQUESTED,
            data={"key": "movement.climb_speed", "value": 9}
        )
        self.bus.emit(EVENT_CONFIG_CHANGE_REQUESTED, data="garbage")

        self.assertEqual(config.get_value("movement.climb_speed"), 9)

    def test_available_characters(self):
        config = Config(bus=self.bus)

        self.assertIn("miku", config.choices("selected_character"))


    def test_failed_save_keeps_previous_file(self):
        config = Config(bus=self.bus)
        config.set_value("fps", 30)
        before = self.config_file.read_text(encoding="utf-8")

        errors = []
        self.bus.on(EVENT_ERROR, errors.append)

        with mock.patch("core.config.json.dump", side_effect=OSError("disk full")):
            config.set_value("fps", 45)

        self.assertEqual(self.config_file.read_text(encoding="utf-8"), before)
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
