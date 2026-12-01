"""PySide6 UI smoke tests for borderless window, edge detection, resizing, and panels."""

from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication

from services.audio_service import AudioService
from services.database import DatabaseService
from services.reward_service import RewardService
from services.settings_service import SettingsService
from ui.main_window import MainWindow


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_main_window_borderless_and_edge_detection(tmp_path: Path) -> None:
    _get_app()
    settings_svc = SettingsService(tmp_path / "settings.json")
    db_svc = DatabaseService(tmp_path / "ui.db")
    reward_svc = RewardService(db_svc)
    audio_svc = AudioService(settings_svc.settings)

    win = MainWindow(settings_svc, db_svc, reward_svc, audio_svc)
    assert bool(win.windowFlags() & Qt.FramelessWindowHint)
    assert win.testAttribute(Qt.WA_TranslucentBackground)

    # Edge detection zone near corner vs center
    win.resize(720, 600)
    assert win._is_in_edge_zone(QPoint(10, 10)) is True
    assert win._is_in_edge_zone(QPoint(360, 300)) is False

    # Resize hit-testing on corners & edges
    assert win._hit_test_edges(QPoint(2, 2)) == "TL"
    assert win._hit_test_edges(QPoint(718, 598)) == "BR"
    assert win._hit_test_edges(QPoint(360, 300)) == ""

    # Panel navigation smoke test
    win._show_page(win.settings_panel)
    assert win.stack.currentWidget() is win.settings_panel
    win._show_page(win.leaderboard_panel)
    assert win.stack.currentWidget() is win.leaderboard_panel
    win._show_page(win.shop_panel)
    assert win.stack.currentWidget() is win.shop_panel
    win._show_page(win.game_widget)
    assert win.stack.currentWidget() is win.game_widget

    win.close()
