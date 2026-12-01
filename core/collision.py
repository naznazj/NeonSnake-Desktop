"""Collision detection helpers for walls and self-intersection."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CollisionResult:
    wall_hit: bool = False
    self_hit: bool = False

    @property
    def any_hit(self) -> bool:
        return self.wall_hit or self.self_hit


def check_collision(
    next_head: tuple[int, int],
    body_segments: list[tuple[int, int]],
    grid_size: int,
    wall_collision: bool,
    self_collision: bool,
    will_grow: bool = False,
    ghost_mode: bool = False,
) -> CollisionResult:
    """Evaluate wall and self-collision for the proposed next head coordinate."""
    nx, ny = next_head
    wall_hit = wall_collision and (nx < 0 or ny < 0 or nx >= grid_size or ny >= grid_size)

    # Tail vacates its cell unless the snake is about to grow
    check_body = body_segments if will_grow else body_segments[:-1]
    self_hit = self_collision and not ghost_mode and (next_head in check_body)

    return CollisionResult(wall_hit=wall_hit, self_hit=self_hit)
