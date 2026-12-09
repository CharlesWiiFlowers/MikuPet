import tkinter as tk

from core.character import Character
from systems.platform.focus import force_focus
from core.events.event_bus import EventBus
from core.events.event_types import (
    EVENT_SPRITE_FRAME_CHANGED,
    EVENT_ON_PADDING_CHANGE,
    ENGINE_RENDER,
    EVENT_DRAG,
    EVENT_DRAG_END,
    EVENT_CHARACTER_CLICKED,
    EVENT_CONTEXT_MENU_REQUESTED,
    EVENT_CONFIG_LOADED,
    EVENT_CONFIG_UPDATE,
    EVENT_ERROR
)

TRANSPARENT_COLOR = "#96C8FA"

# A press and release closer than this (in px) is a click, not a drag.
CLICK_TOLERANCE = 4

class Renderer:

    def __init__(self, bus: EventBus, character: Character):

        self.bus = bus
        self.character = character

        # One window per character, all sharing the World's hidden Tk root.
        self.root = tk.Toplevel()

        self.frame_padding = [10, 10]
        self.drag_offset_x = 0
        self.drag_offset_y = 0
        self.press_position = None

        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        self.root.configure(bg=TRANSPARENT_COLOR)

        self.windowing_system = self.root.tk.call("tk", "windowingsystem")
        self.window_shape = None

        if self.windowing_system == "x11":
            self._init_window_shape()
        else:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)

        self.canvas = tk.Canvas(
            self.root,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0
        )
        self.canvas.pack()

        self.current_frame = None

        self.sprite_id = self.canvas.create_image(
            0,
            0,
            anchor=tk.NW
        )

        # Render events
        self.root.bind("<ButtonPress-1>", self._on_mouse_press)
        self.root.bind("<ButtonRelease-1>", self._on_mouse_release)
        self.root.bind("<FocusIn>", self._handle_focus_in)
        self.root.bind("<FocusOut>", self._handle_focus_out)
        self.root.bind("<B1-Motion>", self._on_drag)
        self.root.bind("<Button-3>", self._on_right_click)

        self.bus.on(
            EVENT_SPRITE_FRAME_CHANGED,
            self._on_sprite_changed
        )

        self.bus.on(
            ENGINE_RENDER,
            self._on_render
        )

        self.bus.on(
            EVENT_ON_PADDING_CHANGE,
            self._on_padding_changed
        )

        self.bus.on(
            EVENT_CONFIG_LOADED,
            self._load_config
        )

        self.bus.on(
            EVENT_CONFIG_UPDATE,
            self._load_config
        )

    def _init_window_shape(self):
        try:
            from systems.platform.Linux.window_shape import WindowShape
            self.window_shape = WindowShape(self.root)
        except OSError as e:
            self.bus.emit(EVENT_ERROR, data={"error": f"Window transparency is unavailable: {e}"}, source=self)

    def destroy(self):
        if self.window_shape is not None:
            self.window_shape.destroy()

        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _load_config(self, event):
        self.root.attributes("-topmost", bool(event.source.get("always_on_top", True)))

    def _on_right_click(self, event):
        self.bus.emit(
            EVENT_CONTEXT_MENU_REQUESTED,
            source=self,
            data={
                "x": event.x_root,
                "y": event.y_root
            }
        )

    def _handle_focus_in(self, event):
        self.character.has_focus = True

    def _handle_focus_out(self, event):
        self.character.has_focus = False

    def _on_mouse_press(self, event):
        if self.windowing_system == "x11":
            force_focus(self.root)

        self.drag_offset_x = event.x
        self.drag_offset_y = event.y
        self.press_position = (event.x_root, event.y_root)

        self.character.is_dragging = True

    def _on_mouse_release(self, event):
        self.bus.emit(EVENT_DRAG_END, source=self)

        if self.press_position is not None:
            press_x, press_y = self.press_position
            self.press_position = None

            if abs(event.x_root - press_x) <= CLICK_TOLERANCE and abs(event.y_root - press_y) <= CLICK_TOLERANCE:
                self.bus.emit(EVENT_CHARACTER_CLICKED, source=self)
        #self.character.has_focus = False

    def _on_drag(self, event):

        # Once the pointer leaves the click tolerance, this press is a drag, even if it comes back.
        if self.press_position is not None:
            press_x, press_y = self.press_position
            if abs(event.x_root - press_x) > CLICK_TOLERANCE or abs(event.y_root - press_y) > CLICK_TOLERANCE:
                self.press_position = None

        if self.character.has_focus == False: return

        self.character.is_dragging = True

        mouse_x = self.root.winfo_pointerx()
        mouse_y = self.root.winfo_pointery()

        self.bus.emit(
           EVENT_DRAG,
           data={
               "mouse_x": mouse_x,
               "mouse_y": mouse_y,
               "offset_x": self.drag_offset_x,
               "offset_y": self.drag_offset_y
           }
       )


    def _on_padding_changed(self, event):
        self.frame_padding = event.data

    def _on_sprite_changed(self, event):

        self.current_frame = event.data

    def _on_render(self, event):

        if self.current_frame is None:
            return

        self.canvas.itemconfig(
            self.sprite_id,
            image=self.current_frame
        )

        width = self.current_frame.width()
        height = self.current_frame.height()

        self.canvas.config(
            width=width,
            height=height
        )

        # self.frame_padding[0]
        # self.frame_padding[1]

        self.root.geometry(
            f"{int(width)}x{int(height)}+{int(self.character.position["x"]+self.frame_padding[0])}+{int(self.character.position["y"]-self.frame_padding[1])}"
        )

        try:
            # Reshape before update() so newly exposed pixels are repainted in the same frame.
            if self.window_shape is not None:
                self.window_shape.apply(self.current_frame)

            self.root.update()
        except tk.TclError:
            pass