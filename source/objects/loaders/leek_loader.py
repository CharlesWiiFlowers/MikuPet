import tkinter as tk

from core.file_system import FileSystem


class LeekLoader:
    """Loads the leek sprite (assets/objects/leek.png), scaled down to about SIZE px."""

    SIZE = 50

    _image = None

    @classmethod
    def load(cls) -> tk.PhotoImage:
        if cls._image is None:
            image = tk.PhotoImage(file=FileSystem.assets("objects", "leek.png"))
            factor = max(1, round(max(image.width(), image.height()) / cls.SIZE))
            cls._image = image.subsample(factor)

        return cls._image
