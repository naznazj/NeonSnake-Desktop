"""Unit tests for SQLite3 database, settings persistence, and reward shop."""

from pathlib import Path

from config.settings import AppSettings
from services.database import DatabaseService
from services.reward_service import RewardService
from services.settings_service import SettingsService


def test_settings_persistence(tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    svc = SettingsService(cfg)
    svc.settings.difficulty = "Insane"
    svc.settings.window_opacity = 0.8
    svc.save()

    reloaded = SettingsService(cfg)
    assert reloaded.settings.difficulty == "Insane"
    assert reloaded.settings.window_opacity == 0.8

    reloaded.reset_to_defaults()
    assert reloaded.settings.difficulty == "Normal"


def test_database_leaderboard_and_backup(tmp_path: Path) -> None:
    db = DatabaseService(tmp_path / "test.db")
    db.record_game("Alice", 250, "Hard", 12, 18, 45.2)
    db.record_game("Bob", 120, "Normal", 8, 10, 30.0)

    top = db.get_top_scores(limit=10)
    assert len(top) == 2
    assert top[0]["username"] == "Alice"
    assert top[0]["score"] == 250

    backup_file = tmp_path / "backup.json"
    db.export_backup(backup_file)
    db.reset_leaderboard()
    assert db.get_top_scores(limit=10) == []

    imported = db.import_backup(backup_file)
    assert imported == 2
    assert len(db.get_top_scores(limit=10)) == 2


def test_reward_shop_and_achievements(tmp_path: Path) -> None:
    db = DatabaseService(tmp_path / "shop.db")
    rewards = RewardService(db)
    db.add_coins("Player1", 500)

    ok, _ = rewards.purchase_item("Player1", "skin:cyber_cyan")
    assert ok is True
    assert "skin:cyber_cyan" in db.get_unlocked_items("Player1")

    ok_p, _ = rewards.purchase_item("Player1", "powerup:shield")
    assert ok_p is True
    assert db.get_powerup_inventory("Player1")["shield"] == 1

    db.record_game("Player1", 550, "Insane", 20, 40, 60.0)
    unlocked = rewards.evaluate_post_game("Player1", 550, "Insane", 20)
    keys = {a["key"] for a in unlocked}
    assert {"first_bite", "century", "neon_master", "insane_survivor"}.issubset(keys)
