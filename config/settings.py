"""Application-wide constants, defaults, themes, and path helpers for NeonSnake."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


APP_NAME = "NeonSnake"
APP_VERSION = "1.0.0"


def get_base_dir() -> Path:
    """Return the runtime base directory (supports both source and PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Return writable directory for local SQLite DB, config, and backups."""
    if getattr(sys, "frozen", False):
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            data_dir = Path(local_app) / APP_NAME / "data"
        else:
            data_dir = Path(sys.executable).resolve().parent / "data"
    else:
        data_dir = Path(__file__).resolve().parent.parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_assets_dir() -> Path:
    """Return path to bundled assets directory."""
    return get_base_dir() / "assets"


THEMES: dict[str, dict[str, str]] = {
    "neon": {
        "name": "Neon Arcade",
        "background": "#101010",
        "surface": "#191919",
        "primary": "#39FF14",
        "secondary": "#00D9FF",
        "accent": "#FFD700",
        "danger": "#FF3864",
        "text": "#F5F5F5",
        "muted": "#777777",
        "grid": "#1F2626",
    },
    "minimalist": {
        "name": "Minimalist",
        "background": "#121316",
        "surface": "#1C1E24",
        "primary": "#4ADE80",
        "secondary": "#60A5FA",
        "accent": "#FBBF24",
        "danger": "#F87171",
        "text": "#F3F4F6",
        "muted": "#8B93A1",
        "grid": "#23262E",
    },
    "retro": {
        "name": "Retro Arcade",
        "background": "#0B0E14",
        "surface": "#161B26",
        "primary": "#00FF66",
        "secondary": "#FF00AA",
        "accent": "#FFE600",
        "danger": "#FF2A2A",
        "text": "#E6EDF3",
        "muted": "#6E7681",
        "grid": "#1A2233",
    },
}

DIFFICULTY_CONFIG: dict[str, dict[str, Any]] = {
    "Easy": {
        "base_interval_ms": 150,
        "min_interval_ms": 85,
        "speed_step_ms": 2,
        "score_multiplier": 1.0,
        "coin_multiplier": 1.0,
    },
    "Normal": {
        "base_interval_ms": 115,
        "min_interval_ms": 65,
        "speed_step_ms": 3,
        "score_multiplier": 1.5,
        "coin_multiplier": 1.25,
    },
    "Hard": {
        "base_interval_ms": 85,
        "min_interval_ms": 48,
        "speed_step_ms": 3,
        "score_multiplier": 2.0,
        "coin_multiplier": 1.75,
    },
    "Insane": {
        "base_interval_ms": 62,
        "min_interval_ms": 35,
        "speed_step_ms": 4,
        "score_multiplier": 3.0,
        "coin_multiplier": 2.5,
    },
}


@dataclass
class AppSettings:
    """Persistent user configuration."""

    # Window
    always_on_top: bool = True
    window_opacity: float = 0.94
    window_x: int = 160
    window_y: int = 120
    window_width: int = 720
    window_height: int = 600
    mouse_resizing: bool = True
    lock_movement: bool = False

    # Edge-sensitive HUD visibility
    edge_sensitivity_px: int = 44
    hud_idle_opacity: float = 0.14
    hud_active_opacity: float = 0.96

    # Gameplay
    player_name: str = "Player1"
    difficulty: str = "Normal"
    movement_speed_scale: float = 1.0
    grid_size: int = 24
    wall_collision: bool = True
    self_collision: bool = True
    wrap_around: bool = False
    powerup_frequency: str = "Normal"  # Low, Normal, High

    # Appearance
    theme: str = "neon"
    snake_color: str = "#39FF14"
    background_color: str = "#101010"
    show_grid: bool = True
    animation_intensity: str = "High"  # Off, Low, High
    snake_skin: str = "classic_neon"
    food_skin: str = "energy_orb"
    background_design: str = "cyber_grid"
    neon_effect: str = "soft_glow"
    sound_pack: str = "arcade_8bit"

    # Audio
    master_volume: float = 0.75
    sfx_enabled: bool = True
    music_enabled: bool = False
    muted: bool = False

    # Controls
    key_up: str = "W"
    key_down: str = "S"
    key_left: str = "A"
    key_right: str = "D"
    key_pause: str = "Space"
    key_restart: str = "R"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "AppSettings":
        defaults = asdict(cls())
        merged = {k: raw.get(k, v) for k, v in defaults.items()}
        return cls(**merged)
