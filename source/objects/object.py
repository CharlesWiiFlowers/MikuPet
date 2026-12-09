class Object:
    """State of an object in the world (position, size, physics)."""

    name = "object"

    def __init__(self) -> None:

        self.position: dict[str, float] = {
            "x": 0,
            "y": 0
        }

        self.width = 0
        self.height = 0

        self.is_grabbable = False
        self.is_falling = True

    def update(self, window: dict | None) -> None:
        pass
