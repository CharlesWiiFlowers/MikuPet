from objects.object import Object


class Leek(Object):

    name = "leek"

    GRAVITY = 0.5         # px/frame², added to the fall speed every frame
    MAX_FALL_SPEED = 15

    def __init__(self) -> None:
        super().__init__()

        self.gravity_velocity = 0.0

        # The character going to eat it, so two characters don't go for the same leek.
        self.claimed_by = None

    @property
    def center_x(self) -> float:
        return self.position["x"] + self.width / 2

    def ground(self, window: dict) -> float:
        return window["bottom"] - self.height

    def is_on_ground_of(self, window: dict | None) -> bool:
        """Lying on the bottom of `window`, within its left and right edges."""
        return (
            window is not None
            and not self.is_falling
            and self.position["y"] == self.ground(window)
            and window["left"] <= self.position["x"]
            and self.position["x"] + self.width <= window["right"]
        )

    def update(self, window: dict | None) -> None:
        if window is None:
            return

        ground = self.ground(window)

        # A lower window became active: fall again. A higher one leaves the leek where it is.
        if not self.is_falling and self.position["y"] < ground:
            self.is_falling = True

        if not self.is_falling:
            return

        self.gravity_velocity = min(self.gravity_velocity + self.GRAVITY, self.MAX_FALL_SPEED)
        self.position["y"] += self.gravity_velocity

        if self.position["y"] >= ground:
            self.position["y"] = float(ground)
            self.gravity_velocity = 0.0
            self.is_falling = False
