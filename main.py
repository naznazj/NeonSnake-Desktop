"""Entry point for NeonSnake Desktop — Python Edition."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from services.audio_service import AudioService
from services.database import DatabaseService
from services.reward_service import RewardService
from services.settings_service import SettingsService
from ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("NeonSnake")
    app.setOrganizationName("NeonSnake")

    settings_service = SettingsService()
    db_service = DatabaseService()
    reward_service = RewardService(db_service)
    audio_service = AudioService(settings_service.settings)

    window = MainWindow(
        settings_service=settings_service,
        db_service=db_service,
        reward_service=reward_service,
        audio_service=audio_service,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
