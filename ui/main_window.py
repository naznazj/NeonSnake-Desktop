"""Borderless floating desktop window with edge-sensitive HUD, mouse resizing, and game loop."""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QTimer,
)
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from core.game_engine import GameEngine, GameState
from core.powerups import POWERUP_ORDER
from core.snake import Direction
from services.audio_service import AudioService
from services.database import DatabaseService
from services.reward_service import RewardService
from services.settings_service import SettingsService
from ui.game_widget import GameWidget
from ui.leaderboard_panel import LeaderboardPanel
from ui.settings_panel import SettingsPanel
from ui.shop_panel import ShopPanel
from ui.styles import build_panel_stylesheet


class MainWindow(QMainWindow):
    """Frameless, translucent, mouse-resizable floating desktop arcade widget."""

    RESIZE_MARGIN = 9

    def __init__(
        self,
        settings_service: SettingsService,
        db_service: DatabaseService,
        reward_service: RewardService,
        audio_service: AudioService,
    ) -> None:
        super().__init__()
        self.settings_service = settings_service
        self.settings: AppSettings = settings_service.settings
        self.db = db_service
        self.rewards = reward_service
        self.audio = audio_service

        self._drag_active = False
        self._drag_offset = QPoint()
        self._resize_edges = ""
        self._resize_start_geom = QRect()
        self._resize_start_pos = QPoint()
        self._hud_visible_state: bool | None = None
        self._game_over_recorded = False

        self.setMinimumSize(460, 420)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._apply_window_flags()

        unlocked_p = self._unlocked_powerup_ids()
        self.engine = GameEngine(self.settings, unlocked_powerups=unlocked_p)
        prof = self.db.get_profile(self.settings.player_name)
        self.engine.personal_best = int(prof["personal_best"])

        self._build_ui()
        self._build_tray()
        self._apply_settings(self.settings, initial=True)

        # Install global event filter to track mouse near edges even over child widgets
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        # Fixed-cadence 60 Hz frame timer (game engine uses its own step accumulator)
        self._last_tick = time.monotonic()
        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._on_frame_tick)
        self._frame_timer.start(16)

    def _unlocked_powerup_ids(self) -> list[str]:
        unlocked = self.db.get_unlocked_items(self.settings.player_name)
        return [pid for pid in POWERUP_ORDER if f"powerup:{pid}" in unlocked]

    def _apply_window_flags(self) -> None:
        flags = Qt.FramelessWindowHint | Qt.Window
        if self.settings.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def _build_ui(self) -> None:
        central = QWidget()
        central.setMouseTracking(True)
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Stacked main view (Game Canvas, Settings, Leaderboard, Shop)
        self.stack = QStackedWidget()
        self.stack.setMouseTracking(True)
        root.addWidget(self.stack, 1)

        self.game_widget = GameWidget(
            engine=self.engine,
            settings=self.settings,
            on_activate_powerup=self._activate_inventory_powerup,
        )
        self.settings_panel = SettingsPanel(
            settings=self.settings,
            on_apply=self._on_settings_applied,
            on_reset_position=self._reset_window_position,
            on_close=lambda: self._show_page(self.game_widget),
        )
        self.leaderboard_panel = LeaderboardPanel(
            db=self.db,
            get_username=lambda: self.settings.player_name,
            on_close=lambda: self._show_page(self.game_widget),
        )
        self.shop_panel = ShopPanel(
            db=self.db,
            rewards=self.rewards,
            settings=self.settings,
            on_equip_setting=self._on_equip_setting,
            on_inventory_changed=self._refresh_inventory,
            on_close=lambda: self._show_page(self.game_widget),
        )

        self.stack.addWidget(self.game_widget)
        self.stack.addWidget(self.settings_panel)
        self.stack.addWidget(self.leaderboard_panel)
        self.stack.addWidget(self.shop_panel)

        # Floating edge-sensitive top control bar overlaid on top-right
        self.top_bar = QWidget(central)
        self.top_bar.setMouseTracking(True)
        bar_lay = QHBoxLayout(self.top_bar)
        bar_lay.setContentsMargins(8, 4, 8, 4)
        bar_lay.setSpacing(5)

        self.lbl_badge = QLabel("NEONSNAKE")
        self.lbl_badge.setStyleSheet("color: #39FF14; font-weight: bold; font-size: 11px;")
        bar_lay.addWidget(self.lbl_badge)
        bar_lay.addStretch()

        self.btn_pin = self._make_bar_btn("PIN", "Toggle Always on Top", self._toggle_pin)
        self.btn_shop = self._make_bar_btn("SHOP", "Open Reward Shop", lambda: self._show_page(self.shop_panel))
        self.btn_ranks = self._make_bar_btn("RANKS", "Open Leaderboard", lambda: self._show_page(self.leaderboard_panel))
        self.btn_cfg = self._make_bar_btn("CFG", "Open Settings", lambda: self._show_page(self.settings_panel))
        self.btn_hide = self._make_bar_btn("HIDE", "Hide to Tray", self._hide_to_tray)
        self.btn_min = self._make_bar_btn("_", "Minimize", self.showMinimized)
        self.btn_close = self._make_bar_btn("X", "Close", self.close)
        self.btn_close.setObjectName("DangerBtn")

        for b in (self.btn_pin, self.btn_shop, self.btn_ranks, self.btn_cfg, self.btn_hide, self.btn_min, self.btn_close):
            bar_lay.addWidget(b)

        self._hud_opacity_effect = QGraphicsOpacityEffect(self.top_bar)
        self.top_bar.setGraphicsEffect(self._hud_opacity_effect)
        self._hud_anim = QPropertyAnimation(self._hud_opacity_effect, b"opacity", self)
        self._hud_anim.setDuration(220)
        self._hud_anim.setEasingCurve(QEasingCurve.OutCubic)

        self._refresh_inventory()

    @staticmethod
    def _make_bar_btn(text: str, tip: str, callback) -> QPushButton:
        btn = QPushButton(text)
        btn.setToolTip(tip)
        btn.setFocusPolicy(Qt.NoFocus)
        btn.setFixedHeight(22)
        btn.clicked.connect(callback)
        return btn

    def _build_tray(self) -> None:
        pix = QPixmap(16, 16)
        pix.fill(QColor("#101010"))
        p = QPainter(pix)
        p.setBrush(QColor("#39FF14"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(2, 2, 12, 12, 3, 3)
        p.end()
        icon = QIcon(pix)
        self.setWindowIcon(icon)

        self.tray_icon = QSystemTrayIcon(icon, self)
        menu = QMenu()
        act_show = QAction("Show NeonSnake", self)
        act_show.triggered.connect(self._restore_from_tray)
        act_quit = QAction("Exit", self)
        act_quit.triggered.connect(self.close)
        menu.addAction(act_show)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(
            lambda reason: self._restore_from_tray()
            if reason == QSystemTrayIcon.Trigger
            else None
        )
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon.show()

    def _hide_to_tray(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            self.tray_icon.showMessage("NeonSnake", "Minimized to system tray.", QSystemTrayIcon.Information, 1500)
        else:
            self.showMinimized()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.game_widget.setFocus()

    def _show_page(self, widget: QWidget) -> None:
        if widget is not self.game_widget and self.engine.state == GameState.RUNNING:
            self.engine.state = GameState.PAUSED
        if widget is self.leaderboard_panel:
            self.leaderboard_panel.refresh()
        elif widget is self.shop_panel:
            self.shop_panel.refresh()
        elif widget is self.settings_panel:
            self.settings_panel.load_from_settings(self.settings)

        self.stack.setCurrentWidget(widget)
        if widget is self.game_widget:
            self.game_widget.setFocus()
            self._set_hud_active(False)
        else:
            self._set_hud_active(True)

    def _toggle_pin(self) -> None:
        self.settings.always_on_top = not self.settings.always_on_top
        self._apply_window_flags()
        self.settings_service.save(self.settings)
        self._update_pin_style()

    def _update_pin_style(self) -> None:
        if self.settings.always_on_top:
            self.btn_pin.setStyleSheet("border-color: #39FF14; color: #39FF14;")
        else:
            self.btn_pin.setStyleSheet("")

    def _on_equip_setting(self, key: str, value: str) -> None:
        setattr(self.settings, key, value)
        self._apply_settings(self.settings)

    def _on_settings_applied(self, updated: AppSettings) -> None:
        self._apply_settings(updated)

    def _apply_settings(self, s: AppSettings, initial: bool = False) -> None:
        prev_top = self.settings.always_on_top
        self.settings = s
        self.engine.settings = s
        self.game_widget.settings = s
        self.shop_panel.settings = s
        self.settings_service.save(s)

        self.setStyleSheet(build_panel_stylesheet(s.theme))
        self.setWindowOpacity(max(0.35, min(1.0, s.window_opacity)))
        if initial or prev_top != s.always_on_top:
            self._apply_window_flags()

        if initial:
            self.setGeometry(s.window_x, s.window_y, s.window_width, s.window_height)
        else:
            self.resize(s.window_width, s.window_height)

        self.audio.apply_settings(s)
        self.engine.set_unlocked_powerups(self._unlocked_powerup_ids())
        prof = self.db.get_profile(s.player_name)
        self.engine.personal_best = int(prof["personal_best"])
        self._refresh_inventory()
        self._update_pin_style()
        self._set_hud_active(self.stack.currentWidget() is not self.game_widget)
        self.game_widget.update()

    def _reset_window_position(self) -> None:
        self.settings.window_x = 160
        self.settings.window_y = 120
        self.settings.window_width = 720
        self.settings.window_height = 600
        self.setGeometry(160, 120, 720, 600)
        self.settings_service.save(self.settings)

    def _refresh_inventory(self) -> None:
        inv = self.db.get_powerup_inventory(self.settings.player_name)
        self.game_widget.set_inventory(inv)
        self.engine.set_unlocked_powerups(self._unlocked_powerup_ids())

    def _activate_inventory_powerup(self, powerup_id: str) -> None:
        if self.engine.state != GameState.RUNNING:
            return
        if not self.engine.powerups.can_activate(powerup_id):
            return
        if self.db.consume_powerup(self.settings.player_name, powerup_id):
            if self.engine.activate_inventory_powerup(powerup_id):
                self.audio.play("powerup")
                self._refresh_inventory()

    def _set_hud_active(self, active: bool) -> None:
        if self._hud_visible_state == active:
            return
        self._hud_visible_state = active
        target = self.settings.hud_active_opacity if active else self.settings.hud_idle_opacity
        self._hud_anim.stop()
        self._hud_anim.setStartValue(self._hud_opacity_effect.opacity())
        self._hud_anim.setEndValue(target)
        self._hud_anim.start()

    def _hit_test_edges(self, local_pos: QPoint) -> str:
        if not self.settings.mouse_resizing:
            return ""
        m = self.RESIZE_MARGIN
        edges = ""
        if local_pos.y() <= m:
            edges += "T"
        elif local_pos.y() >= self.height() - m:
            edges += "B"
        if local_pos.x() <= m:
            edges += "L"
        elif local_pos.x() >= self.width() - m:
            edges += "R"
        return edges

    def _update_cursor_for_edges(self, edges: str) -> None:
        cursor_map = {
            "T": Qt.SizeVerCursor,
            "B": Qt.SizeVerCursor,
            "L": Qt.SizeHorCursor,
            "R": Qt.SizeHorCursor,
            "TL": Qt.SizeFDiagCursor,
            "BR": Qt.SizeFDiagCursor,
            "TR": Qt.SizeBDiagCursor,
            "BL": Qt.SizeBDiagCursor,
        }
        if edges in cursor_map:
            self.setCursor(cursor_map[edges])
        else:
            self.unsetCursor()

    def _is_in_edge_zone(self, local_pos: QPoint) -> bool:
        z = max(10, self.settings.edge_sensitivity_px)
        return (
            local_pos.x() <= z
            or local_pos.y() <= z
            or local_pos.x() >= self.width() - z
            or local_pos.y() >= self.height() - z
            or self.top_bar.geometry().contains(local_pos)
        )

    def eventFilter(self, watched: Any, event: QEvent) -> bool:
        if event.type() == QEvent.MouseMove and self.isVisible():
            local_pos = self.mapFromGlobal(QCursor.pos())
            if self.rect().contains(local_pos):
                if self.stack.currentWidget() is self.game_widget:
                    self._set_hud_active(self._is_in_edge_zone(local_pos))
                if not self._resize_edges and not self._drag_active:
                    self._update_cursor_for_edges(self._hit_test_edges(local_pos))
        elif event.type() == QEvent.Leave and watched is self:
            if self.stack.currentWidget() is self.game_widget and not self._resize_edges:
                self._set_hud_active(False)
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self.top_bar.setGeometry(8, 6, max(200, self.width() - 16), 30)
        self.settings.window_width = self.width()
        self.settings.window_height = self.height()

    def moveEvent(self, event) -> None:  # type: ignore[override]
        super().moveEvent(event)
        self.settings.window_x = self.x()
        self.settings.window_y = self.y()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.LeftButton:
            local_pos = event.position().toPoint()
            edges = self._hit_test_edges(local_pos)
            if edges:
                self._resize_edges = edges
                self._resize_start_geom = self.geometry()
                self._resize_start_pos = event.globalPosition().toPoint()
                return
            if not self.settings.lock_movement and (
                local_pos.y() <= 44 or self.stack.currentWidget() is self.game_widget
            ):
                self._drag_active = True
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._resize_edges:
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            g = QRect(self._resize_start_geom)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()
            if "L" in self._resize_edges:
                new_left = min(g.right() - min_w + 1, g.left() + delta.x())
                g.setLeft(new_left)
            if "R" in self._resize_edges:
                g.setRight(max(g.left() + min_w - 1, g.right() + delta.x()))
            if "T" in self._resize_edges:
                new_top = min(g.bottom() - min_h + 1, g.top() + delta.y())
                g.setTop(new_top)
            if "B" in self._resize_edges:
                g.setBottom(max(g.top() + min_h - 1, g.bottom() + delta.y()))
            self.setGeometry(g)
            return
        if self._drag_active:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.LeftButton:
            if self._resize_edges or self._drag_active:
                self._resize_edges = ""
                self._drag_active = False
                self.settings_service.save(self.settings)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if self.stack.currentWidget() is not self.game_widget:
            if event.key() == Qt.Key_Escape:
                self._show_page(self.game_widget)
                return
            super().keyPressEvent(event)
            return

        key = event.key()
        text = event.text().upper()
        s = self.settings

        if key == Qt.Key_Up or text == s.key_up:
            self.engine.set_direction(Direction.UP)
        elif key == Qt.Key_Down or text == s.key_down:
            self.engine.set_direction(Direction.DOWN)
        elif key == Qt.Key_Left or text == s.key_left:
            self.engine.set_direction(Direction.LEFT)
        elif key == Qt.Key_Right or text == s.key_right:
            self.engine.set_direction(Direction.RIGHT)
        elif (s.key_pause.lower() == "space" and key == Qt.Key_Space) or (text and text == s.key_pause.upper()):
            if self.engine.state == GameState.GAME_OVER:
                self._restart_game()
            else:
                self.engine.toggle_pause()
                self.audio.play("click")
        elif text and text == s.key_restart.upper():
            self._restart_game()
        elif Qt.Key_1 <= key <= Qt.Key_7:
            idx = key - Qt.Key_1
            if 0 <= idx < len(POWERUP_ORDER):
                self._activate_inventory_powerup(POWERUP_ORDER[idx])
        else:
            super().keyPressEvent(event)
            return
        self.game_widget.update()

    def _restart_game(self) -> None:
        self._game_over_recorded = False
        self.engine.reset(auto_start=True)
        self.audio.play("click")
        self.game_widget.update()

    def _on_frame_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.1, max(0.0, now - self._last_tick))
        self._last_tick = now

        if self.stack.currentWidget() is self.game_widget:
            events = self.engine.update(dt)
            if events.ate_food:
                self.audio.play("eat")
            if events.collected_powerup:
                self.audio.play("powerup")
            if events.shield_used or events.extra_life_used:
                self.audio.play("shield")
            if events.game_over and not self._game_over_recorded:
                self._game_over_recorded = True
                self.audio.play("gameover")
                self.db.record_game(
                    username=self.settings.player_name,
                    score=self.engine.score,
                    difficulty=self.settings.difficulty,
                    food_eaten=self.engine.food_eaten,
                    coins_earned=self.engine.coins_earned,
                    duration_sec=self.engine.elapsed_sec,
                )
                self.rewards.evaluate_post_game(
                    username=self.settings.player_name,
                    score=self.engine.score,
                    difficulty=self.settings.difficulty,
                    food_eaten=self.engine.food_eaten,
                )
                prof = self.db.get_profile(self.settings.player_name)
                self.engine.personal_best = int(prof["personal_best"])
            self.game_widget.update()
        elif self.engine.state == GameState.READY:
            self._game_over_recorded = False

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.settings.window_x = self.x()
        self.settings.window_y = self.y()
        self.settings.window_width = self.width()
        self.settings.window_height = self.height()
        self.settings_service.save(self.settings)
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        super().closeEvent(event)
