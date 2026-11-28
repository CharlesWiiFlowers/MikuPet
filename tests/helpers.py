import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE = REPO_ROOT / "source"

if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from core.events.event_bus import EventBus  # noqa: E402


class TempRootTestCase(unittest.TestCase):
    """Runs each test against an isolated project root (data/ + assets/)."""

    copy_assets = False

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

        if self.copy_assets:
            shutil.copytree(REPO_ROOT / "assets", self.tmp / "assets")
        else:
            (self.tmp / "assets").symlink_to(REPO_ROOT / "assets")

        patcher = mock.patch("core.file_system.FileSystem.root", return_value=self.tmp)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.bus = EventBus()
        self.events = []
        self.bus.on_all(self.events.append)

    @property
    def config_file(self) -> Path:
        return self.tmp / "data" / "config.json"

    def write_config(self, text: str):
        self.config_file.parent.mkdir(exist_ok=True)
        self.config_file.write_text(text, encoding="utf-8")

    def emitted(self, event_type: str) -> list:
        return [event for event in self.events if event.event_type == event_type]
