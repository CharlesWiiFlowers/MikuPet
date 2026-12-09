"""
MikuPet context menu.
"""

import tkinter as tk

from core.events.event_bus import EventBus
from core.character import Character
from systems.platform.focus import force_focus
from systems.monitor_bounds import work_area
from core.events.event_types import (
    EVENT_CONTEXT_MENU_REQUESTED,
    EVENT_ACTION_REQUESTED_KILL,
    EVENT_ACTION_REQUESTED_KILL_ALL,
    EVENT_SPAWN_REQUESTED,
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    EVENT_CONFIG_CHANGE_REQUESTED
)


class ContextMenu:

    # Miku colors
    BACKGROUND = "#1B263B"
    PANEL = "#2E3A59"
    ACCENT = "#39C5BB"
    ACCENT_HOVER = "#5DE2D6"
    TEXT = "#FFFFFF"

    def __init__(self, bus: EventBus, character: Character, population=None):

        self.bus = bus

        self.character = character

        # Returns how many characters are on the desktop (None: only this one).
        self.population = population

        self.config = None

        self.window = None
        self.container = None
        self.position = (0, 0)
        self.click = (0, 0)

        self.setting_vars: dict[str, tk.Variable] = {}

        self.bus.on(
            EVENT_CONTEXT_MENU_REQUESTED,
            self._on_context_menu_requested
        )

        self.bus.on(
            EVENT_CONFIG_LOADED,
            self._load_config
        )

        self.bus.on(
            EVENT_CONFIG_UPDATE,
            self._on_config_updated
        )

    def _load_config(self, event):
        self.config = event.source

    def _on_config_updated(self, event):
        self._load_config(event)
        self._refresh_setting_values()

    def _on_context_menu_requested(self, event):
        self.character.set_focus()

        self.click = (event.data["x"], event.data["y"])

        x = event.data["x"] + 50
        y = event.data["y"] - 100

        self._show(x, y)

    def _show(self, x: int, y: int):

        if self.window is not None:
            self._close()

        self.position = (x, y)

        self.window = tk.Toplevel()

        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)

        self.window.configure(
            bg=self.ACCENT
        )

        self.container = tk.Frame(
            self.window,
            bg=self.PANEL,
            bd=0
        )
        self.container.pack(
            padx=2,
            pady=2
        )

        self._show_actions()

        self.window.bind(
            "<FocusOut>",
            self._on_focus_out
        )

        self.window.update_idletasks()
        force_focus(self.window)

    def _show_actions(self):

        self._clear()

        self._title("Do an action")

        if self.config is not None and self.config.available_characters():
            self._button("Spawn", self._show_spawn)

        self._button("Kill", self._kill)

        if self.population is not None and self.population() > 1:
            self._button("Kill all", self._kill_all)

        if self.config is not None:
            self._button("Settings", self._show_settings)

        self._place()

    def _show_spawn(self):

        self._clear()

        self._title("Spawn")

        for name in self.config.available_characters():
            self._button(name.capitalize(), lambda name=name: self._spawn(name))

        self._button("Back", self._show_actions, pady=(10, 6))

        self._place()

    def _spawn(self, name: str):

        # Next to this character; gravity takes it from there.
        self.bus.emit(
            EVENT_SPAWN_REQUESTED,
            source=self,
            data={
                "character": name,
                "x": self.character.position["x"] + self.character.width + 10,
                "y": self.character.position["y"]
            }
        )

        self._close()

    def _show_settings(self):

        self._clear()

        self._title("Settings")

        for category in self.config.CATEGORIES:

            settings = [
                setting for setting in self.config.SETTINGS
                if setting.get("category") == category
            ]

            if not settings:
                continue

            tk.Label(
                self.container,
                text=category,
                font=("Segoe UI", 9, "bold"),
                fg=self.ACCENT_HOVER,
                bg=self.PANEL,
                anchor="w",
                padx=12
            ).pack(
                fill="x",
                pady=(6, 2)
            )

            for setting in settings:
                self._setting_row(setting)

        self._button("Back", self._show_actions, pady=(10, 6))

        self._refresh_setting_values()

        self._place()

    def _setting_row(self, setting: dict):

        key = setting["key"]

        row = tk.Frame(
            self.container,
            bg=self.PANEL
        )
        row.pack(
            fill="x",
            padx=12,
            pady=2
        )

        if setting["type"] == "bool":
            variable = tk.BooleanVar(master=self.window)

            tk.Checkbutton(
                row,
                text=setting["label"],
                variable=variable,
                font=("Segoe UI", 9),
                fg=self.TEXT,
                bg=self.PANEL,
                activeforeground=self.TEXT,
                activebackground=self.PANEL,
                selectcolor=self.BACKGROUND,
                highlightthickness=0,
                bd=0,
                anchor="w",
                command=lambda: self._request_change(key, variable.get())
            ).pack(
                fill="x"
            )

            self.setting_vars[key] = variable
            return

        tk.Label(
            row,
            text=setting["label"],
            font=("Segoe UI", 9),
            fg=self.TEXT,
            bg=self.PANEL,
            anchor="w"
        ).pack(
            side="left"
        )

        variable = tk.StringVar(master=self.window)

        spinbox_options = {
            "textvariable": variable,
            "width": 8,
            "font": ("Segoe UI", 9),
            "fg": self.TEXT,
            "bg": self.BACKGROUND,
            "buttonbackground": self.PANEL,
            "insertbackground": self.TEXT,
            "relief": "flat",
            "highlightthickness": 0,
            "command": lambda: self._request_change(key, variable.get())
        }

        if setting["type"] == "choice":
            spinbox_options["values"] = tuple(self.config.choices(key))
            spinbox_options["state"] = "readonly"
            spinbox_options["readonlybackground"] = self.BACKGROUND
        else:
            spinbox_options["from_"] = setting["min"]
            spinbox_options["to"] = setting["max"]
            spinbox_options["increment"] = 1

        spinbox = tk.Spinbox(row, **spinbox_options)
        spinbox.pack(
            side="right",
            padx=(12, 0)
        )

        spinbox.bind("<Return>", lambda event: self._request_change(key, variable.get()))
        spinbox.bind("<FocusOut>", lambda event: self._request_change(key, variable.get()))

        self.setting_vars[key] = variable

    def _request_change(self, key: str, value):

        self.bus.emit(
            EVENT_CONFIG_CHANGE_REQUESTED,
            source=self,
            data={
                "key": key,
                "value": value
            }
        )

        # Show the stored value (clamped, or reverted when rejected).
        self._refresh_setting_values()

    def _refresh_setting_values(self):

        if self.config is None:
            return

        for key, variable in self.setting_vars.items():
            value = self.config.get_value(key)

            try:
                if isinstance(variable, tk.BooleanVar):
                    variable.set(bool(value))
                elif variable.get() != str(value):
                    variable.set(str(value))
            except tk.TclError:
                pass

    def _title(self, text: str):

        tk.Label(
            self.container,
            text=text,
            font=("Segoe UI", 10, "bold"),
            fg=self.ACCENT,
            bg=self.PANEL,
            padx=16,
            pady=10
        ).pack(
            fill="x"
        )

    def _button(self, text: str, command, pady=(0, 6)):

        tk.Button(
            self.container,
            text=text,
            font=("Segoe UI", 9),
            fg=self.TEXT,
            bg=self.PANEL,
            activeforeground=self.TEXT,
            activebackground=self.ACCENT,
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=18,
            pady=7,
            command=command
        ).pack(
            fill="x",
            padx=6,
            pady=pady
        )

    def _clear(self):

        self.setting_vars = {}

        for widget in self.container.winfo_children():
            widget.destroy()

    def _place(self):

        self.window.update_idletasks()

        x, y = self.position

        # Keep the panel inside the monitor that was clicked.
        left, top, width, height = work_area(self.window, *self.click)
        x = max(left, min(x, left + width - self.window.winfo_reqwidth()))
        y = max(top, min(y, top + height - self.window.winfo_reqheight()))

        self.window.geometry(
            f"+{x}+{y}"
        )

        self.window.focus_set()

    def _on_focus_out(self, event):

        if self.window is None:
            return

        # Focus may move between widgets of the panel; only close when it leaves the panel.
        self.window.after(100, self._close_if_unfocused)

    def _close_if_unfocused(self):

        if self.window is None:
            return

        try:
            focused = self.window.focus_get()
        except (KeyError, tk.TclError):
            focused = None

        if focused is None or focused.winfo_toplevel() is not self.window:
            self._close()

    def _kill(self):

        self.bus.emit(
            EVENT_ACTION_REQUESTED_KILL,
            source=self
        )

        self._close()

    def _kill_all(self):

        self.bus.emit(
            EVENT_ACTION_REQUESTED_KILL_ALL,
            source=self
        )

        self._close()

    def _close(self):

        if self.window is None:
            return

        try:
            self.window.destroy()
        except tk.TclError:
            pass

        self.window = None
        self.container = None
        self.setting_vars = {}

        self.character.set_focus(False)
