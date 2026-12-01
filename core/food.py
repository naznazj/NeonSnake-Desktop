"""Food spawning and magnet attraction logic."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class FoodItem:
    x: int
    y: int
    value: int = 10
    is_bonus: bool = False


class FoodManager:
    """Handles food placement and magnet pull on the grid."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.food: FoodItem | None = None

    def spawn(
        self,
        grid_size: int,
        occupied: set[tuple[int, int]],
        is_bonus: bool = False,
    ) -> FoodItem | None:
        free_cells = [
            (x, y)
            for x in range(grid_size)
            for y in range(grid_size)
            if (x, y) not in occupied
        ]
        if not free_cells:
            self.food = None
            return None
        fx, fy = self.rng.choice(free_cells)
        self.food = FoodItem(x=fx, y=fy, value=25 if is_bonus else 10, is_bonus=is_bonus)
        return self.food

    def pull_toward(
        self,
        target: tuple[int, int],
        occupied: set[tuple[int, int]],
        max_distance: int = 6,
    ) -> None:
        """Move food one cell closer to the snake head if within magnet range."""
        if self.food is None:
            return
        tx, ty = target
        dist = abs(tx - self.food.x) + abs(ty - self.food.y)
        if dist == 0 or dist > max_distance:
            return
        step_x = 0 if tx == self.food.x else (1 if tx > self.food.x else -1)
        step_y = 0 if ty == self.food.y else (1 if ty > self.food.y else -1)
        candidates = []
        if abs(tx - self.food.x) >= abs(ty - self.food.y):
            if step_x:
                candidates.append((self.food.x + step_x, self.food.y))
            if step_y:
                candidates.append((self.food.x, self.food.y + step_y))
        else:
            if step_y:
                candidates.append((self.food.x, self.food.y + step_y))
            if step_x:
                candidates.append((self.food.x + step_x, self.food.y))

        for nx, ny in candidates:
            if (nx, ny) not in occupied or (nx, ny) == target:
                self.food.x = nx
                self.food.y = ny
                return
