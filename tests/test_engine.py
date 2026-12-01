"""Unit tests for core Snake game engine, collisions, food, and power-ups."""

from config.settings import AppSettings
from core.food import FoodItem
from core.game_engine import GameEngine, GameState
from core.snake import Direction


def test_snake_movement_and_turn_buffering() -> None:
    settings = AppSettings(grid_size=20)
    engine = GameEngine(settings)
    engine.start()
    start_head = engine.snake.head

    # Queue UP then LEFT in one tick; should not allow instant 180 into body
    engine.set_direction(Direction.UP)
    engine.set_direction(Direction.LEFT)
    engine._step()
    assert engine.snake.head == (start_head[0], start_head[1] - 1)
    engine._step()
    assert engine.snake.head == (start_head[0] - 1, start_head[1] - 1)


def test_wall_collision_vs_wrap_around() -> None:
    s_wall = AppSettings(grid_size=12, wall_collision=True, wrap_around=False)
    e1 = GameEngine(s_wall)
    e1.reset(auto_start=True)
    for _ in range(15):
        e1._step()
        if e1.state == GameState.GAME_OVER:
            break
    assert e1.state == GameState.GAME_OVER

    s_wrap = AppSettings(grid_size=12, wall_collision=True, wrap_around=True)
    e2 = GameEngine(s_wrap)
    e2.reset(auto_start=True)
    for _ in range(15):
        e2._step()
    assert e2.state == GameState.RUNNING


def test_food_eat_and_double_score() -> None:
    settings = AppSettings(grid_size=20, difficulty="Easy")
    engine = GameEngine(settings)
    engine.reset(auto_start=True)
    hx, hy = engine.snake.head
    engine.food_manager.food = FoodItem(x=hx + 1, y=hy, value=10)
    engine.activate_inventory_powerup("double_score")

    ev = engine._step()
    assert ev.ate_food is True
    assert engine.score == 20
    assert engine.food_eaten == 1
    assert engine.coins_earned >= 1


def test_shield_and_extra_life_protect_from_collision() -> None:
    settings = AppSettings(grid_size=12, wall_collision=True, wrap_around=False)
    engine = GameEngine(settings)
    engine.reset(auto_start=True)
    engine.powerups.activate("shield")
    engine.powerups.activate("extra_life")

    # Drive into right wall -> shield absorbs
    shield_used = False
    for _ in range(10):
        ev = engine._step()
        if ev.shield_used:
            shield_used = True
            break
    assert shield_used is True
    assert engine.state == GameState.RUNNING

    # Trigger self-collision into a non-tail segment -> extra life revives
    engine.snake.body.clear()
    engine.snake.body.extend([(5, 5), (5, 4), (4, 4), (4, 5), (4, 6)])
    engine.snake.direction = Direction.LEFT
    ev2 = engine._step()
    assert ev2.extra_life_used is True
    assert engine.state == GameState.RUNNING


def test_ghost_mode_and_magnet_and_speed_modifiers() -> None:
    settings = AppSettings(grid_size=20)
    engine = GameEngine(settings)
    engine.reset(auto_start=True)

    normal_iv = engine.current_step_interval_ms()
    engine.activate_inventory_powerup("speed_boost")
    assert engine.current_step_interval_ms() < normal_iv

    engine.activate_inventory_powerup("slow_motion")
    assert engine.current_step_interval_ms() > normal_iv

    # Magnet pulls food closer
    hx, hy = engine.snake.head
    engine.food_manager.food = FoodItem(x=hx + 4, y=hy, value=10)
    engine.activate_inventory_powerup("magnet")
    engine._step()
    assert engine.food_manager.food.x < hx + 4

    # Ghost mode ignores self-collision
    engine.activate_inventory_powerup("ghost_mode")
    assert engine.powerups.is_active("ghost_mode")
