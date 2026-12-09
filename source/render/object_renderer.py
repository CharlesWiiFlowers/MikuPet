import tkinter as tk

from core.events.event_bus import EventBus
from core.events.event_types import ENGINE_RENDER, EVENT_CONFIG_LOADED, EVENT_CONFIG_UPDATE, EVENT_ERROR
from objects.object import Object
from render.renderer import TRANSPARENT_COLOR


class ObjectRenderer:
    """A borderless, transparent window showing one object's image."""

    def __init__(self, bus: EventBus, obj: Object, image: tk.PhotoImage) -> None:
        self.bus = bus
        self.obj = obj
        self.image = image

        self.root = tk.Toplevel()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT_COLOR)

        canvas = tk.Canvas(
            self.root,
            width=image.width(),
            height=image.height(),
            bg=TRANSPARENT_COLOR,
            highlightthickness=0
        )
        canvas.pack()
        canvas.create_image(0, 0, anchor=tk.NW, image=image)

        self.window_shape = None
        if self.root.tk.call("tk", "windowingsystem") == "x11":
            try:
                from systems.platform.Linux.window_shape import WindowShape
                self.window_shape = WindowShape(self.root)
            except OSError as e:
                self.bus.emit(EVENT_ERROR, data={"error": f"Window transparency is unavailable: {e}"}, source=self)
        else:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)

        self.shaped = False

        self.bus.on(ENGINE_RENDER, self._on_render)
        self.bus.on(EVENT_CONFIG_LOADED, self._load_config)
        self.bus.on(EVENT_CONFIG_UPDATE, self._load_config)

    def _load_config(self, event):
        self.root.attributes("-topmost", bool(event.source.get("always_on_top", True)))

    def _on_render(self, event):
        self.root.geometry(
            f"{self.image.width()}x{self.image.height()}+{int(self.obj.position['x'])}+{int(self.obj.position['y'])}"
        )

        try:
            if self.window_shape is not None and not self.shaped:
                self.window_shape.apply(self.image)
                self.shaped = True

            self.root.update_idletasks()
        except tk.TclError:
            pass

    def destroy(self):
        if self.window_shape is not None:
            self.window_shape.destroy()

        try:
            self.root.destroy()
        except tk.TclError:
            pass
