"""
This module contains the WindowSystem class, which is responsible for managing window-related events and interactions within the application.
"""

from core.events.event_bus import EventBus
from core.events import event_types
import platform

class WindowSystem:
    def __init__(self, bus: EventBus, pid: int, app_has_focus=None):
        self.bus = bus
        self.pid = pid  # MikuPet's own windows are not followed

        # On X11 MikuPet's windows are not managed, so focusing one (e.g. opening
        # the menu) reports the desktop: the other characters would fall to it.
        self.app_has_focus = app_has_focus or (lambda: False)
        self.os_name = platform.system()
        self.get_active_window_rect = self._active_window_source()

        self.previous_window_rect = 0
        self.previous_window_rect_sides = (0,0,0,0)
        
        self.bus.on(event_types.ENGINE_PRE_UPDATE, self.check_window)

    def _active_window_source(self):
        if self.os_name == "Windows":
            from systems.platform.Windows.get_active_window import get_active_window_rect
            return get_active_window_rect

        if self.os_name == "Linux":
            from systems.platform.Linux.get_active_window import get_active_window_rect
            return get_active_window_rect

        return None

    def check_window(self, event):
        if self.get_active_window_rect is not None:

            rect = self.get_active_window_rect(self.bus)

            # No foreground window (e.g. while focus moves to or from the context menu).
            # An empty rect would make WalkUp climb towards y=0 and Miku fly off the screen.
            if rect[4] == 0:
                return

            if rect[5] == 0 and self.app_has_focus():
                return

            if rect[4] != self.previous_window_rect or rect[0:4] != self.previous_window_rect_sides:
                self.previous_window_rect = rect[4]
                self.previous_window_rect_sides = rect[0:4]

                if self.pid == rect[5]:
                    return
                
                self.bus.emit(
                    event_name=event_types.WINDOW_STATE_UPDATED,
                    data={'left': rect[0], 'top': rect[1], 'right': rect[2], 'bottom': rect[3], 'pid': rect[5]},
                    source=self
                )