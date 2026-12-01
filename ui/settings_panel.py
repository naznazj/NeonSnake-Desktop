"""Resizable tabbed Settings Panel covering Window, Gameplay, Appearance, Audio, and Controls."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings


class SettingsPanel(QFrame):
    """Floating translucent settings overlay with live apply and persistence."""

    def __init__(
        self,
        settings: AppSettings,
        on_apply: Callable[[AppSettings], None],
        on_reset_position: Callable[[], None],
        on_close: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self.settings = settings
        self.on_apply = on_apply
        self.on_reset_position = on_reset_position
        self.on_close = on_close
        self._build_ui()
        self.load_from_settings(settings)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("SETTINGS")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()
        close_btn = QPushButton("Back to Game")
        close_btn.clicked.connect(self.on_close)
        header.addWidget(close_btn)
        root.addLayout(header)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._wrap_scroll(self._build_window_tab()), "Window")
        self.tabs.addTab(self._wrap_scroll(self._build_gameplay_tab()), "Gameplay")
        self.tabs.addTab(self._wrap_scroll(self._build_appearance_tab()), "Appearance")
        self.tabs.addTab(self._wrap_scroll(self._build_audio_tab()), "Audio")
        self.tabs.addTab(self._wrap_scroll(self._build_controls_tab()), "Controls")

        footer = QHBoxLayout()
        reset_btn = QPushButton("Reset Defaults")
        reset_btn.setObjectName("DangerBtn")
        reset_btn.clicked.connect(self._reset_defaults)
        apply_btn = QPushButton("Save & Apply")
        apply_btn.setObjectName("PrimaryBtn")
        apply_btn.clicked.connect(self._emit_apply)
        footer.addWidget(reset_btn)
        footer.addStretch()
        footer.addWidget(apply_btn)
        root.addLayout(footer)

    @staticmethod
    def _wrap_scroll(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        scroll.setWidget(widget)
        return scroll

    def _build_window_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(8)

        self.chk_always_on_top = QCheckBox("Keep window always on top")
        self.chk_mouse_resize = QCheckBox("Enable mouse edge/corner resizing")
        self.chk_lock_move = QCheckBox("Lock window position")

        self.sld_opacity = QSlider(Qt.Horizontal)
        self.sld_opacity.setRange(35, 100)

        self.spn_width = QSpinBox()
        self.spn_width.setRange(420, 1920)
        self.spn_width.setSingleStep(20)

        self.spn_height = QSpinBox()
        self.spn_height.setRange(380, 1200)
        self.spn_height.setSingleStep(20)

        self.spn_edge_sens = QSpinBox()
        self.spn_edge_sens.setRange(12, 120)
        self.spn_edge_sens.setSuffix(" px")

        self.sld_hud_idle = QSlider(Qt.Horizontal)
        self.sld_hud_idle.setRange(0, 60)

        self.sld_hud_active = QSlider(Qt.Horizontal)
        self.sld_hud_active.setRange(50, 100)

        btn_reset_pos = QPushButton("Reset Window Position")
        btn_reset_pos.clicked.connect(self.on_reset_position)

        form.addRow("Always on Top:", self.chk_always_on_top)
        form.addRow("Window Opacity:", self.sld_opacity)
        form.addRow("Width:", self.spn_width)
        form.addRow("Height:", self.spn_height)
        form.addRow("Mouse Resizing:", self.chk_mouse_resize)
        form.addRow("Lock Movement:", self.chk_lock_move)
        form.addRow("Edge Detection Zone:", self.spn_edge_sens)
        form.addRow("Idle Edge Opacity:", self.sld_hud_idle)
        form.addRow("Active Edge Opacity:", self.sld_hud_active)
        form.addRow("", btn_reset_pos)
        return w

    def _build_gameplay_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(8)

        self.cmb_difficulty = QComboBox()
        self.cmb_difficulty.addItems(["Easy", "Normal", "Hard", "Insane"])

        self.spn_speed_scale = QDoubleSpinBox()
        self.spn_speed_scale.setRange(0.5, 2.0)
        self.spn_speed_scale.setSingleStep(0.1)

        self.spn_grid_size = QSpinBox()
        self.spn_grid_size.setRange(14, 40)

        self.chk_wall_col = QCheckBox("Wall collision fatal")
        self.chk_self_col = QCheckBox("Self collision fatal")
        self.chk_wrap = QCheckBox("Wrap-around edges (portal mode)")

        self.cmb_powerup_freq = QComboBox()
        self.cmb_powerup_freq.addItems(["Low", "Normal", "High"])

        form.addRow("Difficulty:", self.cmb_difficulty)
        form.addRow("Speed Multiplier:", self.spn_speed_scale)
        form.addRow("Grid Size:", self.spn_grid_size)
        form.addRow("Wall Collision:", self.chk_wall_col)
        form.addRow("Self Collision:", self.chk_self_col)
        form.addRow("Wrap-Around:", self.chk_wrap)
        form.addRow("Power-Up Frequency:", self.cmb_powerup_freq)
        return w

    def _build_appearance_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(8)

        self.cmb_theme = QComboBox()
        self.cmb_theme.addItem("Neon Arcade", "neon")
        self.cmb_theme.addItem("Minimalist", "minimalist")
        self.cmb_theme.addItem("Retro Arcade", "retro")

        self.txt_snake_color = QLineEdit()
        btn_snake_col = QPushButton("Pick")
        btn_snake_col.clicked.connect(lambda: self._pick_color(self.txt_snake_color))
        row_sc = QHBoxLayout()
        row_sc.addWidget(self.txt_snake_color)
        row_sc.addWidget(btn_snake_col)

        self.txt_bg_color = QLineEdit()
        btn_bg_col = QPushButton("Pick")
        btn_bg_col.clicked.connect(lambda: self._pick_color(self.txt_bg_color))
        row_bg = QHBoxLayout()
        row_bg.addWidget(self.txt_bg_color)
        row_bg.addWidget(btn_bg_col)

        self.chk_show_grid = QCheckBox("Show grid lines")
        self.cmb_anim = QComboBox()
        self.cmb_anim.addItems(["Off", "Low", "High"])

        form.addRow("Theme:", self.cmb_theme)
        form.addRow("Snake Color:", row_sc)
        form.addRow("Background Color:", row_bg)
        form.addRow("Grid Visibility:", self.chk_show_grid)
        form.addRow("Animation Intensity:", self.cmb_anim)
        return w

    def _build_audio_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(8)

        self.sld_volume = QSlider(Qt.Horizontal)
        self.sld_volume.setRange(0, 100)
        self.chk_sfx = QCheckBox("Enable sound effects")
        self.chk_music = QCheckBox("Enable ambient music cue")
        self.chk_mute = QCheckBox("Mute all audio")

        form.addRow("Master Volume:", self.sld_volume)
        form.addRow("Sound Effects:", self.chk_sfx)
        form.addRow("Music:", self.chk_music)
        form.addRow("Mute:", self.chk_mute)
        return w

    def _build_controls_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(8)

        self.txt_player = QLineEdit()
        self.txt_up = QLineEdit()
        self.txt_down = QLineEdit()
        self.txt_left = QLineEdit()
        self.txt_right = QLineEdit()
        self.txt_pause = QLineEdit()
        self.txt_restart = QLineEdit()

        form.addRow("Player Username:", self.txt_player)
        form.addRow("Move Up (+ ArrowUp):", self.txt_up)
        form.addRow("Move Down (+ ArrowDown):", self.txt_down)
        form.addRow("Move Left (+ ArrowLeft):", self.txt_left)
        form.addRow("Move Right (+ ArrowRight):", self.txt_right)
        form.addRow("Pause Shortcut:", self.txt_pause)
        form.addRow("Restart Shortcut:", self.txt_restart)
        return w

    def _pick_color(self, target: QLineEdit) -> None:
        col = QColorDialog.getColor(parent=self)
        if col.isValid():
            target.setText(col.name())

    def load_from_settings(self, s: AppSettings) -> None:
        self.settings = s
        self.chk_always_on_top.setChecked(s.always_on_top)
        self.sld_opacity.setValue(int(s.window_opacity * 100))
        self.spn_width.setValue(s.window_width)
        self.spn_height.setValue(s.window_height)
        self.chk_mouse_resize.setChecked(s.mouse_resizing)
        self.chk_lock_move.setChecked(s.lock_movement)
        self.spn_edge_sens.setValue(s.edge_sensitivity_px)
        self.sld_hud_idle.setValue(int(s.hud_idle_opacity * 100))
        self.sld_hud_active.setValue(int(s.hud_active_opacity * 100))

        self.cmb_difficulty.setCurrentText(s.difficulty)
        self.spn_speed_scale.setValue(s.movement_speed_scale)
        self.spn_grid_size.setValue(s.grid_size)
        self.chk_wall_col.setChecked(s.wall_collision)
        self.chk_self_col.setChecked(s.self_collision)
        self.chk_wrap.setChecked(s.wrap_around)
        self.cmb_powerup_freq.setCurrentText(s.powerup_frequency)

        idx = self.cmb_theme.findData(s.theme)
        self.cmb_theme.setCurrentIndex(max(0, idx))
        self.txt_snake_color.setText(s.snake_color)
        self.txt_bg_color.setText(s.background_color)
        self.chk_show_grid.setChecked(s.show_grid)
        self.cmb_anim.setCurrentText(s.animation_intensity)

        self.sld_volume.setValue(int(s.master_volume * 100))
        self.chk_sfx.setChecked(s.sfx_enabled)
        self.chk_music.setChecked(s.music_enabled)
        self.chk_mute.setChecked(s.muted)

        self.txt_player.setText(s.player_name)
        self.txt_up.setText(s.key_up)
        self.txt_down.setText(s.key_down)
        self.txt_left.setText(s.key_left)
        self.txt_right.setText(s.key_right)
        self.txt_pause.setText(s.key_pause)
        self.txt_restart.setText(s.key_restart)

    def _emit_apply(self) -> None:
        s = self.settings
        s.always_on_top = self.chk_always_on_top.isChecked()
        s.window_opacity = self.sld_opacity.value() / 100.0
        s.window_width = self.spn_width.value()
        s.window_height = self.spn_height.value()
        s.mouse_resizing = self.chk_mouse_resize.isChecked()
        s.lock_movement = self.chk_lock_move.isChecked()
        s.edge_sensitivity_px = self.spn_edge_sens.value()
        s.hud_idle_opacity = self.sld_hud_idle.value() / 100.0
        s.hud_active_opacity = self.sld_hud_active.value() / 100.0

        s.difficulty = self.cmb_difficulty.currentText()
        s.movement_speed_scale = self.spn_speed_scale.value()
        s.grid_size = self.spn_grid_size.value()
        s.wall_collision = self.chk_wall_col.isChecked()
        s.self_collision = self.chk_self_col.isChecked()
        s.wrap_around = self.chk_wrap.isChecked()
        s.powerup_frequency = self.cmb_powerup_freq.currentText()

        s.theme = str(self.cmb_theme.currentData() or "neon")
        s.snake_color = self.txt_snake_color.text().strip() or "#39FF14"
        s.background_color = self.txt_bg_color.text().strip() or "#101010"
        s.show_grid = self.chk_show_grid.isChecked()
        s.animation_intensity = self.cmb_anim.currentText()

        s.master_volume = self.sld_volume.value() / 100.0
        s.sfx_enabled = self.chk_sfx.isChecked()
        s.music_enabled = self.chk_music.isChecked()
        s.muted = self.chk_mute.isChecked()

        s.player_name = self.txt_player.text().strip() or "Player1"
        s.key_up = (self.txt_up.text().strip() or "W").upper()
        s.key_down = (self.txt_down.text().strip() or "S").upper()
        s.key_left = (self.txt_left.text().strip() or "A").upper()
        s.key_right = (self.txt_right.text().strip() or "D").upper()
        s.key_pause = self.txt_pause.text().strip() or "Space"
        s.key_restart = (self.txt_restart.text().strip() or "R").upper()

        self.on_apply(s)

    def _reset_defaults(self) -> None:
        fresh = AppSettings()
        self.load_from_settings(fresh)
        self.on_apply(fresh)
