"""Shared theme palettes and QSS stylesheet builders for NeonSnake."""

from __future__ import annotations

from config.settings import THEMES


def get_theme(theme_key: str) -> dict[str, str]:
    return THEMES.get(theme_key, THEMES["neon"])


def build_panel_stylesheet(theme_key: str) -> str:
    t = get_theme(theme_key)
    return f"""
    QWidget {{
        color: {t['text']};
        font-family: "Consolas", "Cascadia Mono", "Segoe UI", monospace;
        font-size: 12px;
    }}
    QFrame#PanelCard {{
        background-color: rgba(25, 25, 25, 228);
        border: 1px solid {t['secondary']};
        border-radius: 12px;
    }}
    QLabel#SectionTitle {{
        color: {t['secondary']};
        font-size: 13px;
        font-weight: bold;
        letter-spacing: 1px;
    }}
    QLabel#MutedLabel {{
        color: {t['muted']};
        font-size: 11px;
    }}
    QPushButton {{
        background-color: #20232A;
        color: {t['text']};
        border: 1px solid #323846;
        border-radius: 6px;
        padding: 5px 10px;
    }}
    QPushButton:hover {{
        border-color: {t['primary']};
        color: {t['primary']};
    }}
    QPushButton:pressed {{
        background-color: #14161A;
    }}
    QPushButton#PrimaryBtn {{
        background-color: rgba(57, 255, 20, 38);
        border: 1px solid {t['primary']};
        color: {t['primary']};
        font-weight: bold;
    }}
    QPushButton#DangerBtn {{
        border: 1px solid {t['danger']};
        color: {t['danger']};
    }}
    QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
        background-color: #14161A;
        color: {t['text']};
        border: 1px solid #303642;
        border-radius: 5px;
        padding: 4px 8px;
    }}
    QComboBox:focus, QSpinBox:focus, QLineEdit:focus {{
        border-color: {t['secondary']};
    }}
    QCheckBox {{
        spacing: 8px;
    }}
    QSlider::groove:horizontal {{
        height: 5px;
        background: #2A2E37;
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {t['primary']};
        width: 12px;
        height: 12px;
        margin: -4px 0;
        border-radius: 6px;
    }}
    QTableWidget {{
        background-color: #131519;
        gridline-color: #242830;
        border: 1px solid #2C313C;
        border-radius: 6px;
    }}
    QHeaderView::section {{
        background-color: #1B1E26;
        color: {t['secondary']};
        padding: 5px;
        border: none;
        border-bottom: 1px solid #2C313C;
        font-weight: bold;
    }}
    QTabWidget::pane {{
        border: 1px solid #2A2F3A;
        border-radius: 8px;
        background-color: rgba(20, 22, 26, 200);
    }}
    QTabBar::tab {{
        background: #181A20;
        color: {t['muted']};
        padding: 6px 12px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background: #222630;
        color: {t['primary']};
        border-bottom: 2px solid {t['primary']};
    }}
    """
