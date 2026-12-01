"""Snake entity, direction handling, and grid movement."""

from __future__ import annotations

from collections import deque
from enum import Enum


class Direction(Enum):
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    def is_opposite(self, other: "Direction") -> bool:
        dx1, dy1 = self.value
        dx2, dy2 = other.value
        return dx1 == -dx2 and dy1 == -dy2


class Snake:
    """Grid-based snake with buffered direction turns."""

    def __init__(self, start_x: int, start_y: int, initial_length: int = 3) -> None:
        self.body: deque[tuple[int, int]] = deque(
            (start_x - i, start_y) for i in range(initial_length)
        )
        self.direction: Direction = Direction.RIGHT
        self._turn_queue: deque[Direction] = deque(maxlen=2)
        self.pending_growth: int = 0

    @property
    def head(self) -> tuple[int, int]:
        return self.body[0]

    @property
    def segments(self) -> list[tuple[int, int]]:
        return list(self.body)

    def queue_direction(self, new_dir: Direction) -> None:
        last_planned = self._turn_queue[-1] if self._turn_queue else self.direction
        if new_dir == last_planned or new_dir.is_opposite(last_planned):
            return
        self._turn_queue.append(new_dir)

    def next_head(self, grid_size: int, wrap_around: bool) -> tuple[int, int]:
        if self._turn_queue:
            self.direction = self._turn_queue.popleft()
        dx, dy = self.direction.value
        nx = self.head[0] + dx
        ny = self.head[1] + dy
        if wrap_around:
            nx %= grid_size
            ny %= grid_size
        return nx, ny

    def advance(self, new_head: tuple[int, int]) -> None:
        self.body.appendleft(new_head)
        if self.pending_growth > 0:
            self.pending_growth -= 1
        else:
            self.body.pop()

    def grow(self, amount: int = 1) -> None:
        self.pending_growth += max(1, amount)
