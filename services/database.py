"""SQLite3 persistence layer for leaderboards, player profiles, achievements, and inventory."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from config.settings import get_data_dir


DEFAULT_UNLOCKED_ITEMS = {
    "skin:classic_neon",
    "food:energy_orb",
    "theme:neon",
    "theme:minimalist",
    "theme:retro",
    "effect:soft_glow",
    "bg:cyber_grid",
    "sound:arcade_8bit",
    "powerup:speed_boost",
    "powerup:slow_motion",
}


class DatabaseService:
    """Thread-safe local SQLite3 database manager."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (get_data_dir() / "neonsnake.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    username TEXT PRIMARY KEY,
                    personal_best INTEGER NOT NULL DEFAULT 0,
                    total_games INTEGER NOT NULL DEFAULT 0,
                    coins INTEGER NOT NULL DEFAULT 100,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    difficulty TEXT NOT NULL,
                    food_eaten INTEGER NOT NULL DEFAULT 0,
                    coins_earned INTEGER NOT NULL DEFAULT 0,
                    duration_sec REAL NOT NULL DEFAULT 0,
                    played_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_scores_rank
                    ON scores (score DESC, played_at DESC);

                CREATE TABLE IF NOT EXISTS achievements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    achievement_key TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    reward_coins INTEGER NOT NULL DEFAULT 0,
                    unlocked_at TEXT NOT NULL,
                    UNIQUE (username, achievement_key)
                );

                CREATE TABLE IF NOT EXISTS unlocked_items (
                    username TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (username, item_id)
                );

                CREATE TABLE IF NOT EXISTS powerup_inventory (
                    username TEXT NOT NULL,
                    powerup_id TEXT NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (username, powerup_id)
                );
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    def ensure_profile(self, username: str) -> dict[str, Any]:
        username = (username or "Player1").strip() or "Player1"
        now = self._now_iso()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM profiles WHERE username = ?", (username,)
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO profiles (username, personal_best, total_games, coins, created_at, updated_at)
                    VALUES (?, 0, 0, 120, ?, ?)
                    """,
                    (username, now, now),
                )
                for item_id in DEFAULT_UNLOCKED_ITEMS:
                    conn.execute(
                        "INSERT OR IGNORE INTO unlocked_items (username, item_id, unlocked_at) VALUES (?, ?, ?)",
                        (username, item_id, now),
                    )
                for pid, qty in (("speed_boost", 2), ("slow_motion", 2)):
                    conn.execute(
                        "INSERT OR IGNORE INTO powerup_inventory (username, powerup_id, quantity) VALUES (?, ?, ?)",
                        (username, pid, qty),
                    )
                row = conn.execute(
                    "SELECT * FROM profiles WHERE username = ?", (username,)
                ).fetchone()
        return dict(row)  # type: ignore[arg-type]

    def get_profile(self, username: str) -> dict[str, Any]:
        return self.ensure_profile(username)

    def record_game(
        self,
        username: str,
        score: int,
        difficulty: str,
        food_eaten: int,
        coins_earned: int,
        duration_sec: float,
    ) -> dict[str, Any]:
        profile = self.ensure_profile(username)
        now = self._now_iso()
        new_best = max(int(profile["personal_best"]), int(score))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scores (username, score, difficulty, food_eaten, coins_earned, duration_sec, played_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (username, score, difficulty, food_eaten, coins_earned, round(duration_sec, 1), now),
            )
            conn.execute(
                """
                UPDATE profiles
                SET personal_best = ?,
                    total_games = total_games + 1,
                    coins = coins + ?,
                    updated_at = ?
                WHERE username = ?
                """,
                (new_best, coins_earned, now, username),
            )
        return self.get_profile(username)

    def get_top_scores(
        self, limit: int = 10, difficulty: str | None = None
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if difficulty and difficulty != "All":
                rows = conn.execute(
                    """
                    SELECT id, username, score, difficulty, food_eaten, coins_earned, duration_sec, played_at
                    FROM scores
                    WHERE difficulty = ?
                    ORDER BY score DESC, played_at DESC
                    LIMIT ?
                    """,
                    (difficulty, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, username, score, difficulty, food_eaten, coins_earned, duration_sec, played_at
                    FROM scores
                    ORDER BY score DESC, played_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_player_history(self, username: str, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, username, score, difficulty, food_eaten, coins_earned, duration_sec, played_at
                FROM scores
                WHERE username = ?
                ORDER BY played_at DESC, id DESC
                LIMIT ?
                """,
                (username, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def add_coins(self, username: str, amount: int) -> int:
        self.ensure_profile(username)
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET coins = MAX(0, coins + ?), updated_at = ? WHERE username = ?",
                (amount, now, username),
            )
            row = conn.execute(
                "SELECT coins FROM profiles WHERE username = ?", (username,)
            ).fetchone()
        return int(row["coins"]) if row else 0

    def spend_coins(self, username: str, amount: int) -> bool:
        profile = self.ensure_profile(username)
        if profile["coins"] < amount:
            return False
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE profiles SET coins = coins - ?, updated_at = ? WHERE username = ? AND coins >= ?",
                (amount, now, username, amount),
            )
        return True

    def unlock_achievement(
        self,
        username: str,
        achievement_key: str,
        title: str,
        description: str,
        reward_coins: int,
    ) -> bool:
        self.ensure_profile(username)
        now = self._now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM achievements WHERE username = ? AND achievement_key = ?",
                (username, achievement_key),
            ).fetchone()
            if existing:
                return False
            conn.execute(
                """
                INSERT INTO achievements (username, achievement_key, title, description, reward_coins, unlocked_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (username, achievement_key, title, description, reward_coins, now),
            )
            if reward_coins > 0:
                conn.execute(
                    "UPDATE profiles SET coins = coins + ?, updated_at = ? WHERE username = ?",
                    (reward_coins, now, username),
                )
        return True

    def get_achievements(self, username: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT achievement_key, title, description, reward_coins, unlocked_at
                FROM achievements
                WHERE username = ?
                ORDER BY unlocked_at DESC
                """,
                (username,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_unlocked_items(self, username: str) -> set[str]:
        self.ensure_profile(username)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT item_id FROM unlocked_items WHERE username = ?", (username,)
            ).fetchall()
        return {r["item_id"] for r in rows}

    def unlock_item(self, username: str, item_id: str) -> None:
        self.ensure_profile(username)
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO unlocked_items (username, item_id, unlocked_at) VALUES (?, ?, ?)",
                (username, item_id, now),
            )

    def get_powerup_inventory(self, username: str) -> dict[str, int]:
        self.ensure_profile(username)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT powerup_id, quantity FROM powerup_inventory WHERE username = ?",
                (username,),
            ).fetchall()
        return {r["powerup_id"]: int(r["quantity"]) for r in rows}

    def add_powerup(self, username: str, powerup_id: str, delta: int = 1) -> int:
        self.ensure_profile(username)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO powerup_inventory (username, powerup_id, quantity)
                VALUES (?, ?, MAX(0, ?))
                ON CONFLICT(username, powerup_id)
                DO UPDATE SET quantity = MAX(0, quantity + excluded.quantity)
                """,
                (username, powerup_id, delta),
            )
            row = conn.execute(
                "SELECT quantity FROM powerup_inventory WHERE username = ? AND powerup_id = ?",
                (username, powerup_id),
            ).fetchone()
        return int(row["quantity"]) if row else 0

    def consume_powerup(self, username: str, powerup_id: str) -> bool:
        self.ensure_profile(username)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT quantity FROM powerup_inventory WHERE username = ? AND powerup_id = ?",
                (username, powerup_id),
            ).fetchone()
            if not row or int(row["quantity"]) <= 0:
                return False
            conn.execute(
                "UPDATE powerup_inventory SET quantity = quantity - 1 WHERE username = ? AND powerup_id = ?",
                (username, powerup_id),
            )
        return True

    def reset_leaderboard(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM scores")
            conn.execute("UPDATE profiles SET personal_best = 0")

    def export_backup(self, file_path: Path) -> None:
        with self._connect() as conn:
            payload = {
                "exported_at": self._now_iso(),
                "profiles": [dict(r) for r in conn.execute("SELECT * FROM profiles").fetchall()],
                "scores": [dict(r) for r in conn.execute("SELECT * FROM scores").fetchall()],
                "achievements": [dict(r) for r in conn.execute("SELECT * FROM achievements").fetchall()],
                "unlocked_items": [dict(r) for r in conn.execute("SELECT * FROM unlocked_items").fetchall()],
                "powerup_inventory": [dict(r) for r in conn.execute("SELECT * FROM powerup_inventory").fetchall()],
            }
        file_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def import_backup(self, file_path: Path) -> int:
        data = json.loads(file_path.read_text(encoding="utf-8"))
        imported_scores = 0
        with self._connect() as conn:
            for p in data.get("profiles", []):
                conn.execute(
                    """
                    INSERT INTO profiles (username, personal_best, total_games, coins, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(username) DO UPDATE SET
                        personal_best = MAX(profiles.personal_best, excluded.personal_best),
                        total_games = MAX(profiles.total_games, excluded.total_games),
                        coins = MAX(profiles.coins, excluded.coins),
                        updated_at = excluded.updated_at
                    """,
                    (
                        p["username"],
                        p.get("personal_best", 0),
                        p.get("total_games", 0),
                        p.get("coins", 100),
                        p.get("created_at", self._now_iso()),
                        p.get("updated_at", self._now_iso()),
                    ),
                )
            for s in data.get("scores", []):
                conn.execute(
                    """
                    INSERT INTO scores (username, score, difficulty, food_eaten, coins_earned, duration_sec, played_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        s["username"],
                        s["score"],
                        s.get("difficulty", "Normal"),
                        s.get("food_eaten", 0),
                        s.get("coins_earned", 0),
                        s.get("duration_sec", 0.0),
                        s.get("played_at", self._now_iso()),
                    ),
                )
                imported_scores += 1
            for a in data.get("achievements", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO achievements (username, achievement_key, title, description, reward_coins, unlocked_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a["username"],
                        a["achievement_key"],
                        a["title"],
                        a.get("description", ""),
                        a.get("reward_coins", 0),
                        a.get("unlocked_at", self._now_iso()),
                    ),
                )
            for item in data.get("unlocked_items", []):
                conn.execute(
                    "INSERT OR IGNORE INTO unlocked_items (username, item_id, unlocked_at) VALUES (?, ?, ?)",
                    (item["username"], item["item_id"], item.get("unlocked_at", self._now_iso())),
                )
            for inv in data.get("powerup_inventory", []):
                conn.execute(
                    """
                    INSERT INTO powerup_inventory (username, powerup_id, quantity)
                    VALUES (?, ?, ?)
                    ON CONFLICT(username, powerup_id) DO UPDATE SET
                        quantity = MAX(powerup_inventory.quantity, excluded.quantity)
                    """,
                    (inv["username"], inv["powerup_id"], inv.get("quantity", 0)),
                )
        return imported_scores
