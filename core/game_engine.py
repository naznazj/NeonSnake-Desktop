"""Core Snake game engine decoupled from Qt rendering and UI animations."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import random

from config.settings import AppSettings, DIFFICULTY_CONFIG
from core.collision import check_collision
from core.food import FoodManager
from core.powerups import POWERUP_SPECS, PowerUpManager
from core.snake import Direction, Snake


class GameState(Enum):
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    GAME_OVER = "game_over"


@dataclass
class GameEvents:
    ate_food: bool = False
    collected_powerup: str | None = None
    shield_used: bool = False
    extra_life_used: bool = False
    game_over: bool = False


class GameEngine:
    """Pure Python Snake game state machine with fixed-step accumulator."""

    def __init__(self, settings: AppSettings, unlocked_powerups: list[str] | None = None) -> None:
        self.settings = settings
        self.unlocked_powerups: list[str] = unlocked_powerups or ["speed_boost", "slow_motion"]
        self.rng = random.Random()
        self.food_manager = FoodManager(self.rng)
        self.powerups = PowerUpManager(self.rng)

        self.state: GameState = GameState.READY
        self.score: int = 0
        self.personal_best: int = 0
        self.food_eaten: int = 0
        self.coins_earned: int = 0
        self.elapsed_sec: float = 0.0
        self._step_accumulator_ms: float = 0.0
        self.status_banner: str = ""
        self._banner_ttl: float = 0.0

        self.snake = Snake(self.settings.grid_size // 2, self.settings.grid_size // 2)
        self.reset(auto_start=False)

    def set_unlocked_powerups(self, unlocked: list[str]) -> None:
        self.unlocked_powerups = [p for p in unlocked if p in POWERUP_SPECS]

    def reset(self, auto_start: bool = True) -> None:
        g = max(12, self.settings.grid_size)
        self.snake = Snake(g // 2, g // 2, initial_length=3)
        self.powerups.reset()
        self.score = 0
        self.food_eaten = 0
        self.coins_earned = 0
        self.elapsed_sec = 0.0
        self._step_accumulator_ms = 0.0
        self.status_banner = ""
        self._banner_ttl = 0.0
        self._spawn_food()
        self.state = GameState.RUNNING if auto_start else GameState.READY

    def start(self) -> None:
        if self.state == GameState.READY:
            self.state = GameState.RUNNING

    def toggle_pause(self) -> None:
        if self.state == GameState.RUNNING:
            self.state = GameState.PAUSED
        elif self.state == GameState.PAUSED:
            self.state = GameState.RUNNING

    def set_direction(self, direction: Direction) -> None:
        if self.state == GameState.READY:
            self.state = GameState.RUNNING
        if self.state == GameState.RUNNING:
            self.snake.queue_direction(direction)

    def current_step_interval_ms(self) -> float:
        diff = DIFFICULTY_CONFIG.get(self.settings.difficulty, DIFFICULTY_CONFIG["Normal"])
        base = float(diff["base_interval_ms"])
        min_ms = float(diff["min_interval_ms"])
        step_ms = float(diff["speed_step_ms"])
        dynamic_ms = max(min_ms, base - self.food_eaten * step_ms)
        scale = max(0.4, min(2.0, 1.0 / max(0.3, self.settings.movement_speed_scale)))
        return dynamic_ms * scale * self.powerups.speed_multiplier()

    def _occupied_cells(self) -> set[tuple[int, int]]:
        occ = set(self.snake.segments)
        if self.food_manager.food is not None:
            occ.add((self.food_manager.food.x, self.food_manager.food.y))
        if self.powerups.spawned is not None:
            occ.add((self.powerups.spawned.x, self.powerups.spawned.y))
        return occ

    def _spawn_food(self) -> None:
        is_bonus = self.food_eaten > 0 and self.food_eaten % 5 == 0
        self.food_manager.spawn(self.settings.grid_size, self._occupied_cells(), is_bonus=is_bonus)

    def _show_banner(self, text: str, ttl: float = 2.0) -> None:
        self.status_banner = text
        self._banner_ttl = ttl

    def activate_inventory_powerup(self, powerup_id: str) -> bool:
        if self.state != GameState.RUNNING:
            return False
        if not self.powerups.can_activate(powerup_id):
            return False
        if self.powerups.activate(powerup_id):
            spec = POWERUP_SPECS[powerup_id]
            self._show_banner(f"{spec.name} Activated!")
            return True
        return False

    def update(self, dt_sec: float) -> GameEvents:
        events = GameEvents()
        if self._banner_ttl > 0:
            self._banner_ttl -= dt_sec
            if self._banner_ttl <= 0:
                self.status_banner = ""

        if self.state != GameState.RUNNING:
            return events

        self.elapsed_sec += dt_sec
        self.powerups.update(
            dt_sec=dt_sec,
            grid_size=self.settings.grid_size,
            occupied=self._occupied_cells(),
            unlocked_powerups=self.unlocked_powerups,
            frequency=self.settings.powerup_frequency,
        )

        self._step_accumulator_ms += dt_sec * 1000.0
        interval_ms = self.current_step_interval_ms()
        # Cap catch-up steps to avoid spiral of death on frame hitch
        steps = 0
        while self._step_accumulator_ms >= interval_ms and steps < 3:
            self._step_accumulator_ms -= interval_ms
            step_ev = self._step()
            events.ate_food = events.ate_food or step_ev.ate_food
            events.collected_powerup = step_ev.collected_powerup or events.collected_powerup
            events.shield_used = events.shield_used or step_ev.shield_used
            events.extra_life_used = events.extra_life_used or step_ev.extra_life_used
            events.game_over = events.game_over or step_ev.game_over
            if events.game_over:
                break
            interval_ms = self.current_step_interval_ms()
            steps += 1
        return events

    def _step(self) -> GameEvents:
        ev = GameEvents()
        g = self.settings.grid_size
        wrap = self.settings.wrap_around
        next_head = self.snake.next_head(g, wrap_around=wrap)

        food = self.food_manager.food
        will_eat = food is not None and next_head == (food.x, food.y)

        col = check_collision(
            next_head=next_head,
            body_segments=self.snake.segments,
            grid_size=g,
            wall_collision=self.settings.wall_collision and not wrap,
            self_collision=self.settings.self_collision,
            will_grow=will_eat or self.snake.pending_growth > 0,
            ghost_mode=self.powerups.is_active("ghost_mode"),
        )

        if col.any_hit:
            if self.powerups.shield_charges > 0:
                self.powerups.shield_charges -= 1
                ev.shield_used = True
                self._show_banner("Shield Absorbed Hit!")
                if col.wall_hit:
                    # Wrap safely to opposite edge when shield absorbs wall hit
                    nx, ny = next_head
                    next_head = (nx % g, ny % g)
                else:
                    return ev
            elif self.powerups.extra_lives > 0:
                self.powerups.extra_lives -= 1
                ev.extra_life_used = True
                self._show_banner("Extra Life Used!")
                # Respawn snake safely at center keeping score & length
                length = len(self.snake.body)
                self.snake = Snake(g // 2, g // 2, initial_length=min(length, g // 2))
                return ev
            else:
                self.state = GameState.GAME_OVER
                ev.game_over = True
                return ev

        self.snake.advance(next_head)

        if will_eat and food is not None:
            diff = DIFFICULTY_CONFIG.get(self.settings.difficulty, DIFFICULTY_CONFIG["Normal"])
            pts = int(round(food.value * diff["score_multiplier"] * self.powerups.score_multiplier()))
            self.score += pts
            self.personal_best = max(self.personal_best, self.score)
            self.food_eaten += 1
            coins = max(1, int(round((2 if food.is_bonus else 1) * diff["coin_multiplier"])))
            self.coins_earned += coins
            self.snake.grow(1)
            self._spawn_food()
            ev.ate_food = True

        # Magnet pulls food toward head after movement
        if self.powerups.is_active("magnet"):
            self.food_manager.pull_toward(self.snake.head, set(self.snake.segments))

        # Check power-up pickup
        if self.powerups.spawned is not None and next_head == (
            self.powerups.spawned.x,
            self.powerups.spawned.y,
        ):
            pid = self.powerups.spawned.powerup_id
            self.powerups.spawned = None
            self.powerups.activate(pid)
            ev.collected_powerup = pid
            spec = POWERUP_SPECS[pid]
            self._show_banner(f"{spec.name}!")

        return ev
