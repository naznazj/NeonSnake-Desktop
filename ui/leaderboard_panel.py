"""Offline SQLite Leaderboard, Player Profile, Achievements, and Backup Panel."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from services.database import DatabaseService


class LeaderboardPanel(QFrame):
    """Displays Top 10/100 rankings, local history, achievements, and backup controls."""

    def __init__(
        self,
        db: DatabaseService,
        get_username: Callable[[], str],
        on_close: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self.db = db
        self.get_username = get_username
        self.on_close = on_close
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("LEADERBOARD & PROFILE")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()
        close_btn = QPushButton("Back to Game")
        close_btn.clicked.connect(self.on_close)
        header.addWidget(close_btn)
        root.addLayout(header)

        self.lbl_profile = QLabel()
        self.lbl_profile.setStyleSheet("font-weight: bold; color: #39FF14;")
        root.addWidget(self.lbl_profile)

        filter_row = QHBoxLayout()
        self.cmb_limit = QComboBox()
        self.cmb_limit.addItem("Top 10", 10)
        self.cmb_limit.addItem("Top 100", 100)
        self.cmb_limit.currentIndexChanged.connect(self.refresh)

        self.cmb_diff = QComboBox()
        self.cmb_diff.addItems(["All", "Easy", "Normal", "Hard", "Insane"])
        self.cmb_diff.currentIndexChanged.connect(self.refresh)

        filter_row.addWidget(QLabel("Show:"))
        filter_row.addWidget(self.cmb_limit)
        filter_row.addWidget(QLabel("Difficulty:"))
        filter_row.addWidget(self.cmb_diff)
        filter_row.addStretch()
        root.addLayout(filter_row)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tbl_ranks = self._make_table(["#", "Player", "Score", "Difficulty", "Date"])
        self.tbl_history = self._make_table(["Score", "Difficulty", "Food", "Coins", "Date"])
        self.tbl_ach = self._make_table(["Achievement", "Description", "Reward", "Unlocked"])

        self.tabs.addTab(self.tbl_ranks, "Rankings")
        self.tabs.addTab(self.tbl_history, "My History")
        self.tabs.addTab(self.tbl_ach, "Achievements")

        actions = QHBoxLayout()
        btn_export = QPushButton("Export Backup")
        btn_export.clicked.connect(self._export_backup)
        btn_import = QPushButton("Import Backup")
        btn_import.clicked.connect(self._import_backup)
        btn_reset = QPushButton("Reset Leaderboard")
        btn_reset.setObjectName("DangerBtn")
        btn_reset.clicked.connect(self._reset_leaderboard)
        actions.addWidget(btn_export)
        actions.addWidget(btn_import)
        actions.addStretch()
        actions.addWidget(btn_reset)
        root.addLayout(actions)

    @staticmethod
    def _make_table(headers: list[str]) -> QTableWidget:
        tbl = QTableWidget(0, len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectRows)
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        return tbl

    def refresh(self) -> None:
        user = self.get_username()
        prof = self.db.get_profile(user)
        achs = self.db.get_achievements(user)
        self.lbl_profile.setText(
            f"Player: {prof['username']}   |   Best: {prof['personal_best']}   |   "
            f"Games: {prof['total_games']}   |   Coins: {prof['coins']}   |   Achievements: {len(achs)}"
        )

        limit = int(self.cmb_limit.currentData() or 10)
        diff = self.cmb_diff.currentText()
        scores = self.db.get_top_scores(limit=limit, difficulty=diff)
        self.tbl_ranks.setRowCount(len(scores))
        for i, row in enumerate(scores):
            vals = [str(i + 1), row["username"], str(row["score"]), row["difficulty"], row["played_at"]]
            for c, val in enumerate(vals):
                self.tbl_ranks.setItem(i, c, QTableWidgetItem(val))

        hist = self.db.get_player_history(user, limit=50)
        self.tbl_history.setRowCount(len(hist))
        for i, row in enumerate(hist):
            vals = [
                str(row["score"]),
                row["difficulty"],
                str(row["food_eaten"]),
                f"+{row['coins_earned']}",
                row["played_at"],
            ]
            for c, val in enumerate(vals):
                self.tbl_history.setItem(i, c, QTableWidgetItem(val))

        self.tbl_ach.setRowCount(len(achs))
        for i, row in enumerate(achs):
            vals = [row["title"], row["description"], f"+{row['reward_coins']}", row["unlocked_at"]]
            for c, val in enumerate(vals):
                self.tbl_ach.setItem(i, c, QTableWidgetItem(val))

    def _export_backup(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export NeonSnake Backup", "neonsnake_backup.json", "JSON (*.json)")
        if path:
            self.db.export_backup(Path(path))
            QMessageBox.information(self, "Backup Exported", "Local leaderboard and profile data exported.")

    def _import_backup(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import NeonSnake Backup", "", "JSON (*.json)")
        if path:
            count = self.db.import_backup(Path(path))
            self.refresh()
            QMessageBox.information(self, "Backup Imported", f"Imported {count} score records.")

    def _reset_leaderboard(self) -> None:
        reply = QMessageBox.question(
            self,
            "Reset Leaderboard",
            "Clear all local leaderboard scores? Your coins and unlocked shop items will be kept.",
        )
        if reply == QMessageBox.Yes:
            self.db.reset_leaderboard()
            self.refresh()
