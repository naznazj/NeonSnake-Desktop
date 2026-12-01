"""QPainter-based Snake game canvas with neon/retro skins and power-up HUD."""

from __future__ import annotations

import math
import time
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from config.settings import AppSettings
from core.game_engine import GameEngine, GameState
from core.powerups import POWERUP_ORDER, POWERUP_SPECS
from ui.styles import get_theme


class GameWidget(QWidget):
    """Lightweight hardware-friendly QPainter renderer for the Snake grid."""

    def __init__(
        self,
        engine: GameEngine,
        settings: AppSettings,
        on_activate_powerup: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine
        self.settings = settings
        self.on_activate_powerup = on_activate_powerup
        self.inventory: dict[str, int] = {}
        self._star_seeds = [((i * 73) % 100 / 100.0, (i * 137) % 100 / 100.0) for i in range(36)]
        self._slot_rects: list[tuple[QRectF, str]] = []
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

    def set_inventory(self, inventory: dict[str, int]) -> None:
        self.inventory = dict(inventory)
        self.update()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.LeftButton and self.on_activate_powerup:
            pos = event.position()
            for rect, pid in self._slot_rects:
                if rect.contains(pos):
                    self.on_activate_powerup(pid)
                    return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        theme = get_theme(self.settings.theme)

        w, h = self.width(), self.height()
        board_rect = self._compute_board_rect(w, h)
        self._draw_background(painter, w, h, board_rect, theme)
        self._draw_grid(painter, board_rect, theme)
        self._draw_food(painter, board_rect, theme)
        self._draw_spawned_powerup(painter, board_rect)
        self._draw_snake(painter, board_rect, theme)
        self._draw_scanlines_if_enabled(painter, board_rect)
        self._draw_hud(painter, w, h, board_rect, theme)
        self._draw_state_overlay(painter, board_rect, theme)

    def _compute_board_rect(self, w: int, h: int) -> QRectF:
        pad_x = 18.0
        pad_top = 46.0
        pad_bottom = 44.0
        avail_w = max(120.0, w - pad_x * 2)
        avail_h = max(120.0, h - pad_top - pad_bottom)
        side = min(avail_w, avail_h)
        left = (w - side) / 2.0
        top = pad_top + (avail_h - side) / 2.0
        return QRectF(left, top, side, side)

    def _draw_background(
        self, painter: QPainter, w: int, h: int, board_rect: QRectF, theme: dict[str, str]
    ) -> None:
        bg_color = QColor(self.settings.background_color or theme["background"])
        bg_color.setAlpha(238)
        painter.setBrush(bg_color)
        painter.setPen(QPen(QColor(theme["secondary"]), 1.2))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 14, 14)

        # Board frame
        board_bg = QColor(theme["surface"])
        board_bg.setAlpha(210)
        painter.setBrush(board_bg)
        border_col = QColor(theme["primary"] if self.engine.state == GameState.RUNNING else theme["muted"])
        border_col.setAlpha(150)
        painter.setPen(QPen(border_col, 1.5))
        painter.drawRoundedRect(board_rect, 8, 8)

        if self.settings.background_design == "starfield":
            t = time.monotonic() * 0.15
            painter.setPen(Qt.NoPen)
            for idx, (sx, sy) in enumerate(self._star_seeds):
                x = board_rect.left() + ((sx + t * (0.2 + (idx % 3) * 0.1)) % 1.0) * board_rect.width()
                y = board_rect.top() + sy * board_rect.height()
                c = QColor(theme["secondary"])
                c.setAlpha(70 + (idx % 4) * 35)
                painter.setBrush(c)
                painter.drawEllipse(QPointF(x, y), 1.3, 1.3)

    def _draw_grid(self, painter: QPainter, board_rect: QRectF, theme: dict[str, str]) -> None:
        if not self.settings.show_grid or self.settings.background_design == "minimal_slate":
            return
        g = max(12, self.settings.grid_size)
        cell = board_rect.width() / g
        grid_col = QColor(theme["grid"])
        grid_col.setAlpha(130)
        painter.setPen(QPen(grid_col, 0.8))
        for i in range(1, g):
            x = board_rect.left() + i * cell
            y = board_rect.top() + i * cell
            painter.drawLine(QPointF(x, board_rect.top()), QPointF(x, board_rect.bottom()))
            painter.drawLine(QPointF(board_rect.left(), y), QPointF(board_rect.right(), y))

    def _cell_rect(self, board_rect: QRectF, gx: int, gy: int, inset: float = 1.5) -> QRectF:
        g = max(12, self.settings.grid_size)
        cell = board_rect.width() / g
        return QRectF(
            board_rect.left() + gx * cell + inset,
            board_rect.top() + gy * cell + inset,
            max(2.0, cell - inset * 2),
            max(2.0, cell - inset * 2),
        )

    def _draw_food(self, painter: QPainter, board_rect: QRectF, theme: dict[str, str]) -> None:
        food = self.engine.food_manager.food
        if food is None:
            return
        rect = self._cell_rect(board_rect, food.x, food.y, inset=2.0)
        pulse = 0.0
        if self.settings.animation_intensity != "Off":
            pulse = 0.12 * math.sin(time.monotonic() * 6.0)
        adj = rect.adjusted(-rect.width() * pulse, -rect.height() * pulse, rect.width() * pulse, rect.height() * pulse)

        base_col = QColor(theme["accent"] if food.is_bonus else "#FF4D6D")
        if self.settings.food_skin == "energy_orb":
            glow = QColor(base_col)
            glow.setAlpha(65)
            painter.setBrush(glow)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(adj.adjusted(-3, -3, 3, 3))
            painter.setBrush(base_col)
            painter.drawEllipse(adj)
        elif self.settings.food_skin == "pixel_apple":
            painter.setBrush(QColor("#EF4444" if not food.is_bonus else theme["accent"]))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(adj, 3, 3)
            painter.setBrush(QColor("#39FF14"))
            painter.drawRect(QRectF(adj.center().x() - 1.5, adj.top() - 2, 3, 3))
        elif self.settings.food_skin == "quantum_gem":
            c = adj.center()
            r = adj.width() * 0.55
            poly = QPolygonF([QPointF(c.x(), c.y() - r), QPointF(c.x() + r, c.y()), QPointF(c.x(), c.y() + r), QPointF(c.x() - r, c.y())])
            painter.setBrush(QColor(theme["secondary"] if not food.is_bonus else theme["accent"]))
            painter.setPen(QPen(QColor("#FFFFFF"), 0.8))
            painter.drawPolygon(poly)
        else:  # star_core
            painter.setBrush(QColor(theme["accent"]))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(adj)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(adj.adjusted(adj.width() * 0.28, adj.height() * 0.28, -adj.width() * 0.28, -adj.height() * 0.28))

    def _draw_spawned_powerup(self, painter: QPainter, board_rect: QRectF) -> None:
        sp = self.engine.powerups.spawned
        if sp is None:
            return
        spec = POWERUP_SPECS[sp.powerup_id]
        rect = self._cell_rect(board_rect, sp.x, sp.y, inset=1.5)
        col = QColor(spec.color)
        halo = QColor(col)
        halo.setAlpha(70)
        painter.setBrush(halo)
        painter.setPen(QPen(col, 1.4))
        painter.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), 5, 5)
        painter.setFont(QFont("Consolas", max(7, int(rect.height() * 0.4)), QFont.Bold))
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(rect, Qt.AlignCenter, spec.short_label[:2])

    def _draw_snake(self, painter: QPainter, board_rect: QRectF, theme: dict[str, str]) -> None:
        segments = self.engine.snake.segments
        if not segments:
            return
        ghost = self.engine.powerups.is_active("ghost_mode")
        skin = self.settings.snake_skin
        base_hex = self.settings.snake_color or theme["primary"]
        if skin == "cyber_cyan":
            base_hex = "#00D9FF"
        elif skin == "golden_dragon":
            base_hex = "#FFD700"

        total = len(segments)
        for idx in range(total - 1, -1, -1):
            gx, gy = segments[idx]
            rect = self._cell_rect(board_rect, gx, gy, inset=1.2)
            if skin == "plasma_pulse":
                t = idx / max(1, total - 1)
                col = QColor(
                    int(0 + 255 * t),
                    int(217 * (1 - t) + 56 * t),
                    int(255 * (1 - t) + 180 * t),
                )
            else:
                col = QColor(base_hex)
                if idx > 0:
                    fade = max(0.45, 1.0 - (idx / max(6, total)) * 0.45)
                    col = col.darker(int(100 + (1.0 - fade) * 70))

            if ghost:
                col.setAlpha(125)

            if idx == 0 and self.settings.neon_effect == "hyper_bloom":
                glow = QColor(col)
                glow.setAlpha(75)
                painter.setBrush(glow)
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), 7, 7)

            painter.setBrush(col)
            painter.setPen(Qt.NoPen)
            radius = 5.0 if idx == 0 else 3.5
            painter.drawRoundedRect(rect, radius, radius)

            if idx == 0:
                if self.engine.powerups.shield_charges > 0:
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(QColor("#39FF14"), 1.6))
                    painter.drawRoundedRect(rect.adjusted(-2.5, -2.5, 2.5, 2.5), 6, 6)
                # Eyes
                painter.setBrush(QColor("#101010"))
                ew = max(2.0, rect.width() * 0.18)
                painter.drawEllipse(QPointF(rect.center().x() - ew, rect.center().y() - ew * 0.5), ew * 0.55, ew * 0.55)
                painter.drawEllipse(QPointF(rect.center().x() + ew, rect.center().y() - ew * 0.5), ew * 0.55, ew * 0.55)

    def _draw_scanlines_if_enabled(self, painter: QPainter, board_rect: QRectF) -> None:
        if self.settings.neon_effect != "scanline_crt":
            return
        painter.setPen(QPen(QColor(0, 0, 0, 38), 1))
        y = int(board_rect.top())
        while y < int(board_rect.bottom()):
            painter.drawLine(int(board_rect.left()), y, int(board_rect.right()), y)
            y += 3

    def _draw_hud(
        self, painter: QPainter, w: int, h: int, board_rect: QRectF, theme: dict[str, str]
    ) -> None:
        # Score & Best in top-left/right below edge bar
        painter.setFont(QFont("Consolas", 10, QFont.Bold))
        painter.setPen(QColor(theme["text"]))
        score_text = f"SCORE {self.engine.score}   BEST {self.engine.personal_best}   COINS +{self.engine.coins_earned}"
        painter.drawText(QRectF(20, 14, w - 210, 24), Qt.AlignLeft | Qt.AlignVCenter, score_text)

        # Active power-ups pills at top of board
        x_cursor = board_rect.left() + 6
        y_pill = board_rect.top() + 6
        painter.setFont(QFont("Consolas", 8, QFont.Bold))
        for pid, act in self.engine.powerups.active.items():
            spec = POWERUP_SPECS[pid]
            pill = QRectF(x_cursor, y_pill, 66, 18)
            c = QColor(spec.color)
            c.setAlpha(45)
            painter.setBrush(c)
            painter.setPen(QPen(QColor(spec.color), 1.0))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor(theme["text"]))
            painter.drawText(pill, Qt.AlignCenter, f"{spec.short_label} {act.remaining_sec:.1f}s")
            x_cursor += 72

        if self.engine.powerups.shield_charges > 0:
            pill = QRectF(x_cursor, y_pill, 56, 18)
            painter.setBrush(QColor(57, 255, 20, 40))
            painter.setPen(QPen(QColor("#39FF14"), 1.0))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor(theme["text"]))
            painter.drawText(pill, Qt.AlignCenter, f"SHD x{self.engine.powerups.shield_charges}")
            x_cursor += 62

        if self.engine.powerups.extra_lives > 0:
            pill = QRectF(x_cursor, y_pill, 52, 18)
            painter.setBrush(QColor(255, 56, 100, 40))
            painter.setPen(QPen(QColor("#FF3864"), 1.0))
            painter.drawRoundedRect(pill, 4, 4)
            painter.setPen(QColor(theme["text"]))
            painter.drawText(pill, Qt.AlignCenter, f"+1 x{self.engine.powerups.extra_lives}")

        # Status banner
        if self.engine.status_banner:
            painter.setFont(QFont("Consolas", 11, QFont.Bold))
            painter.setPen(QColor(theme["accent"]))
            painter.drawText(
                QRectF(board_rect.left(), board_rect.bottom() - 28, board_rect.width(), 22),
                Qt.AlignCenter,
                self.engine.status_banner,
            )

        # Bottom inventory quick-bar (keys 1-7)
        self._slot_rects.clear()
        slot_w = 52.0
        gap = 6.0
        total_w = len(POWERUP_ORDER) * slot_w + (len(POWERUP_ORDER) - 1) * gap
        start_x = (w - total_w) / 2.0
        slot_y = h - 34.0
        painter.setFont(QFont("Consolas", 8, QFont.Bold))
        for idx, pid in enumerate(POWERUP_ORDER):
            spec = POWERUP_SPECS[pid]
            qty = self.inventory.get(pid, 0)
            cd = self.engine.powerups.cooldowns.get(pid, 0.0)
            rect = QRectF(start_x + idx * (slot_w + gap), slot_y, slot_w, 24)
            self._slot_rects.append((rect, pid))

            col = QColor(spec.color if qty > 0 else theme["muted"])
            fill = QColor(col)
            fill.setAlpha(28 if qty > 0 else 14)
            painter.setBrush(fill)
            painter.setPen(QPen(col, 1.0 if qty > 0 else 0.6))
            painter.drawRoundedRect(rect, 5, 5)
            painter.setPen(QColor(theme["text"] if qty > 0 else theme["muted"]))
            label = f"{idx + 1}:{spec.short_label}" if cd <= 0 else f"{cd:.0f}s"
            painter.drawText(rect.adjusted(0, 0, 0, -6), Qt.AlignCenter, label)
            painter.setFont(QFont("Consolas", 7))
            painter.drawText(rect.adjusted(0, 9, -3, 0), Qt.AlignRight | Qt.AlignBottom, f"x{qty}")
            painter.setFont(QFont("Consolas", 8, QFont.Bold))

    def _draw_state_overlay(
        self, painter: QPainter, board_rect: QRectF, theme: dict[str, str]
    ) -> None:
        state = self.engine.state
        if state == GameState.RUNNING:
            return
        overlay = QColor(12, 12, 14, 175)
        painter.setBrush(overlay)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(board_rect, 8, 8)

        painter.setPen(QColor(theme["primary"] if state != GameState.GAME_OVER else theme["danger"]))
        painter.setFont(QFont("Consolas", 20, QFont.Bold))
        title = {
            GameState.READY: "NEONSNAKE",
            GameState.PAUSED: "PAUSED",
            GameState.GAME_OVER: "GAME OVER",
        }[state]
        painter.drawText(board_rect.adjusted(0, -40, 0, 0), Qt.AlignCenter, title)

        painter.setPen(QColor(theme["text"]))
        painter.setFont(QFont("Consolas", 11))
        if state == GameState.READY:
            sub = "Press WASD / Arrows to Start\n[Space] Pause  •  [1-7] Power-Ups"
        elif state == GameState.PAUSED:
            sub = "Press [Space] to Resume  •  [R] Restart"
        else:
            sub = f"Score: {self.engine.score}   |   Coins: +{self.engine.coins_earned}\nPress [R] or Space to Play Again"
        painter.drawText(board_rect.adjusted(0, 32, 0, 0), Qt.AlignCenter, sub)
