"""Power-up definitions, spawning, duration countdowns, and cooldown management."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class PowerUpSpec:
    powerup_id: str
    name: str
    short_label: str
    color: str
    duration_sec: float
    cooldown_sec: float
    description: str


POWERUP_SPECS: dict[str, PowerUpSpec] = {
    "speed_boost": PowerUpSpec(
        "speed_boost", "Speed Boost", "SPD", "#00D9FF", 6.0, 4.0, "Temporarily increases speed"
    ),
    "slow_motion": PowerUpSpec(
        "slow_motion", "Slow Motion", "SLW", "#A78BFA", 7.0, 4.0, "Temporarily slows the snake"
    ),
    "shield": PowerUpSpec(
        "shield", "Shield", "SHD", "#39FF14", 0.0, 5.0, "Protects against one collision"
    ),
    "magnet": PowerUpSpec(
        "magnet", "Magnet", "MAG", "#FF6B6B", 8.0, 5.0, "Attracts nearby food"
    ),
    "double_score": PowerUpSpec(
        "double_score", "Double Score", "2X", "#FFD700", 8.0, 6.0, "Doubles earned points"
    ),
    "ghost_mode": PowerUpSpec(
        "ghost_mode", "Ghost Mode", "GHO", "#E2E8F0", 6.0, 7.0, "Ignores self-collision"
    ),
    "extra_life": PowerUpSpec(
        "extra_life", "Extra Life", "+1", "#FF3864", 0.0, 8.0, "Grants another life"
    ),
}

POWERUP_ORDER = [
    "speed_boost",
    "slow_motion",
    "shield",
    "magnet",
    "double_score",
    "ghost_mode",
    "extra_life",
]


@dataclass
class SpawnedPowerUp:
    powerup_id: str
    x: int
    y: int
    ttl_sec: float = 11.0


@dataclass
class ActivePowerUp:
    powerup_id: str
    remaining_sec: float
    total_sec: float


class PowerUpManager:
    """Manages grid-spawned power-ups, active durations, and per-power-up cooldowns."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.spawned: SpawnedPowerUp | None = None
        self.active: dict[str, ActivePowerUp] = {}
        self.cooldowns: dict[str, float] = {}
        self.shield_charges: int = 0
        self.extra_lives: int = 0
        self._spawn_elapsed: float = 0.0

    def reset(self) -> None:
        self.spawned = None
        self.active.clear()
        self.cooldowns.clear()
        self.shield_charges = 0
        self.extra_lives = 0
        self._spawn_elapsed = 0.0

    def update(
        self,
        dt_sec: float,
        grid_size: int,
        occupied: set[tuple[int, int]],
        unlocked_powerups: list[str],
        frequency: str = "Normal",
    ) -> None:
        # Update active durations
        expired = []
        for pid, act in self.active.items():
            act.remaining_sec -= dt_sec
            if act.remaining_sec <= 0:
                expired.append(pid)
        for pid in expired:
            del self.active[pid]

        # Update cooldowns
        cd_done = []
        for pid, rem in self.cooldowns.items():
            rem -= dt_sec
            if rem <= 0:
                cd_done.append(pid)
            else:
                self.cooldowns[pid] = rem
        for pid in cd_done:
            del self.cooldowns[pid]

        # Update spawned power-up TTL
        if self.spawned is not None:
            self.spawned.ttl_sec -= dt_sec
            if self.spawned.ttl_sec <= 0:
                self.spawned = None
            return

        if not unlocked_powerups:
            return

        interval_map = {"Low": 18.0, "Normal": 11.0, "High": 6.5}
        spawn_interval = interval_map.get(frequency, 11.0)
        self._spawn_elapsed += dt_sec
        if self._spawn_elapsed >= spawn_interval:
            self._spawn_elapsed = 0.0
            self.spawn_random(grid_size, occupied, unlocked_powerups)

    def spawn_random(
        self,
        grid_size: int,
        occupied: set[tuple[int, int]],
        unlocked_powerups: list[str],
    ) -> SpawnedPowerUp | None:
        free_cells = [
            (x, y)
            for x in range(grid_size)
            for y in range(grid_size)
            if (x, y) not in occupied
        ]
        if not free_cells or not unlocked_powerups:
            return None
        pid = self.rng.choice(unlocked_powerups)
        px, py = self.rng.choice(free_cells)
        self.spawned = SpawnedPowerUp(powerup_id=pid, x=px, y=py, ttl_sec=11.0)
        return self.spawned

    def can_activate(self, powerup_id: str) -> bool:
        return powerup_id in POWERUP_SPECS and powerup_id not in self.cooldowns

    def activate(self, powerup_id: str) -> bool:
        spec = POWERUP_SPECS.get(powerup_id)
        if spec is None:
            return False
        if powerup_id == "shield":
            self.shield_charges += 1
        elif powerup_id == "extra_life":
            self.extra_lives += 1
        else:
            # Speed boost and slow motion are mutually exclusive
            if powerup_id == "speed_boost":
                self.active.pop("slow_motion", None)
            elif powerup_id == "slow_motion":
                self.active.pop("speed_boost", None)
            self.active[powerup_id] = ActivePowerUp(
                powerup_id=powerup_id,
                remaining_sec=spec.duration_sec,
                total_sec=spec.duration_sec,
            )
        self.cooldowns[powerup_id] = spec.cooldown_sec
        return True

    def is_active(self, powerup_id: str) -> bool:
        return powerup_id in self.active

    def speed_multiplier(self) -> float:
        if "speed_boost" in self.active:
            return 0.65
        if "slow_motion" in self.active:
            return 1.55
        return 1.0

    def score_multiplier(self) -> int:
        return 2 if "double_score" in self.active else 1
