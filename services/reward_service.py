"""Local reward shop, virtual coin economy, and achievement evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from services.database import DatabaseService


@dataclass(frozen=True)
class ShopItem:
    item_id: str
    category: str  # Snake Skins, Food Skins, Themes, Neon Effects, Backgrounds, Sound Packs, Power-Ups
    name: str
    description: str
    price: int
    setting_key: str | None = None
    setting_value: str | None = None
    powerup_id: str | None = None


SHOP_CATALOG: list[ShopItem] = [
    # Snake Skins
    ShopItem("skin:classic_neon", "Snake Skins", "Classic Neon", "Electric matrix green segments", 0, "snake_skin", "classic_neon"),
    ShopItem("skin:cyber_cyan", "Snake Skins", "Cyber Cyan", "Cool cyan plasma trail", 80, "snake_skin", "cyber_cyan"),
    ShopItem("skin:golden_dragon", "Snake Skins", "Golden Dragon", "Shimmering gold arcade scales", 160, "snake_skin", "golden_dragon"),
    ShopItem("skin:plasma_pulse", "Snake Skins", "Plasma Pulse", "Magenta-to-cyan gradient body", 220, "snake_skin", "plasma_pulse"),
    # Food Skins
    ShopItem("food:energy_orb", "Food Skins", "Energy Orb", "Pulsing neon energy sphere", 0, "food_skin", "energy_orb"),
    ShopItem("food:pixel_apple", "Food Skins", "Pixel Apple", "Retro 8-bit crimson apple", 60, "food_skin", "pixel_apple"),
    ShopItem("food:quantum_gem", "Food Skins", "Quantum Gem", "Rotating diamond crystal", 120, "food_skin", "quantum_gem"),
    ShopItem("food:star_core", "Food Skins", "Star Core", "Radiant golden star", 180, "food_skin", "star_core"),
    # Themes
    ShopItem("theme:neon", "Themes", "Neon Arcade", "High-contrast cyber neon palette", 0, "theme", "neon"),
    ShopItem("theme:minimalist", "Themes", "Minimalist", "Clean matte dark workspace", 0, "theme", "minimalist"),
    ShopItem("theme:retro", "Themes", "Retro Arcade", "80s synth cabinet colors", 0, "theme", "retro"),
    # Neon Effects
    ShopItem("effect:soft_glow", "Neon Effects", "Soft Glow", "Balanced ambient neon aura", 0, "neon_effect", "soft_glow"),
    ShopItem("effect:hyper_bloom", "Neon Effects", "Hyper Bloom", "Intense multi-ring neon halo", 140, "neon_effect", "hyper_bloom"),
    ShopItem("effect:scanline_crt", "Neon Effects", "CRT Scanlines", "Subtle retro arcade scanlines", 150, "neon_effect", "scanline_crt"),
    # Backgrounds
    ShopItem("bg:cyber_grid", "Backgrounds", "Cyber Grid", "Crisp minimalist grid lines", 0, "background_design", "cyber_grid"),
    ShopItem("bg:starfield", "Backgrounds", "Deep Starfield", "Subtle drifting arcade stars", 110, "background_design", "starfield"),
    ShopItem("bg:minimal_slate", "Backgrounds", "Minimal Slate", "Ultra-clean borderless void", 75, "background_design", "minimal_slate"),
    # Sound Packs
    ShopItem("sound:arcade_8bit", "Sound Packs", "8-Bit Arcade", "Classic square-wave retro chimes", 0, "sound_pack", "arcade_8bit"),
    ShopItem("sound:synthwave", "Sound Packs", "Synthwave", "Warm analog synth tones", 90, "sound_pack", "synthwave"),
    ShopItem("sound:minimal_click", "Sound Packs", "Minimalist Click", "Subtle soft UI percussion", 70, "sound_pack", "minimal_click"),
    # Unlockable Power-Ups (unlocks spawning + grants 1 charge; buying again adds +1 charge)
    ShopItem("powerup:speed_boost", "Power-Ups", "Speed Boost", "Temporarily increases movement speed", 40, powerup_id="speed_boost"),
    ShopItem("powerup:slow_motion", "Power-Ups", "Slow Motion", "Temporarily slows the snake", 40, powerup_id="slow_motion"),
    ShopItem("powerup:shield", "Power-Ups", "Shield", "Protects against one collision", 90, powerup_id="shield"),
    ShopItem("powerup:magnet", "Power-Ups", "Magnet", "Attracts nearby food toward head", 110, powerup_id="magnet"),
    ShopItem("powerup:double_score", "Power-Ups", "Double Score", "Doubles all earned points", 120, powerup_id="double_score"),
    ShopItem("powerup:ghost_mode", "Power-Ups", "Ghost Mode", "Temporarily ignores self-collision", 140, powerup_id="ghost_mode"),
    ShopItem("powerup:extra_life", "Power-Ups", "Extra Life", "Grants another life on fatal hit", 180, powerup_id="extra_life"),
]

ACHIEVEMENTS: list[tuple[str, str, str, int]] = [
    ("first_bite", "First Bite", "Eat your first food orb", 25),
    ("century", "Century Club", "Reach 100 points in one game", 50),
    ("neon_master", "Neon Master", "Reach 500 points in one game", 150),
    ("insane_survivor", "Insane Survivor", "Score 200+ on Insane difficulty", 200),
    ("veteran", "Arcade Veteran", "Complete 10 games", 75),
    ("collector", "Collector", "Unlock 3 premium shop items", 100),
]


class RewardService:
    """Manages shop purchases, power-up unlocks, and achievement awards."""

    def __init__(self, db: DatabaseService) -> None:
        self.db = db

    def get_catalog(self) -> list[ShopItem]:
        return list(SHOP_CATALOG)

    def purchase_item(self, username: str, item_id: str) -> tuple[bool, str]:
        item = next((i for i in SHOP_CATALOG if i.item_id == item_id), None)
        if item is None:
            return False, "Unknown item."

        unlocked = self.db.get_unlocked_items(username)
        is_powerup = item.powerup_id is not None

        if item_id in unlocked and not is_powerup:
            return True, "Already unlocked."

        if item.price > 0 and not self.db.spend_coins(username, item.price):
            return False, f"Need {item.price} coins."

        if item_id not in unlocked:
            self.db.unlock_item(username, item_id)

        if is_powerup and item.powerup_id:
            new_qty = self.db.add_powerup(username, item.powerup_id, 1)
            return True, f"{item.name} ready (x{new_qty} in inventory)."

        return True, f"Unlocked {item.name}!"

    def evaluate_post_game(
        self,
        username: str,
        score: int,
        difficulty: str,
        food_eaten: int,
    ) -> list[dict[str, Any]]:
        profile = self.db.get_profile(username)
        unlocked_items = self.db.get_unlocked_items(username)
        newly_unlocked: list[dict[str, Any]] = []

        checks = {
            "first_bite": food_eaten >= 1,
            "century": score >= 100,
            "neon_master": score >= 500,
            "insane_survivor": difficulty == "Insane" and score >= 200,
            "veteran": int(profile["total_games"]) >= 10,
            "collector": len(unlocked_items) >= 13,  # 10 defaults + 3 purchased
        }

        for key, title, desc, reward in ACHIEVEMENTS:
            if checks.get(key) and self.db.unlock_achievement(username, key, title, desc, reward):
                newly_unlocked.append(
                    {"key": key, "title": title, "description": desc, "reward_coins": reward}
                )
        return newly_unlocked
