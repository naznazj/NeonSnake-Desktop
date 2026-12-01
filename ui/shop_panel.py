"""Local Offline Reward Shop for skins, themes, neon effects, sound packs, and power-ups."""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from services.database import DatabaseService
from services.reward_service import RewardService, ShopItem


class ShopPanel(QFrame):
    """Offline shop where players spend earned coins on cosmetics and power-ups."""

    def __init__(
        self,
        db: DatabaseService,
        rewards: RewardService,
        settings: AppSettings,
        on_equip_setting: Callable[[str, str], None],
        on_inventory_changed: Callable[[], None],
        on_close: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self.db = db
        self.rewards = rewards
        self.settings = settings
        self.on_equip_setting = on_equip_setting
        self.on_inventory_changed = on_inventory_changed
        self.on_close = on_close
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("NEON SHOP & REWARDS")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()
        self.lbl_coins = QLabel("Coins: 0")
        self.lbl_coins.setStyleSheet("color: #FFD700; font-weight: bold;")
        header.addWidget(self.lbl_coins)
        close_btn = QPushButton("Back to Game")
        close_btn.clicked.connect(self.on_close)
        header.addWidget(close_btn)
        root.addLayout(header)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Category:"))
        self.cmb_category = QComboBox()
        self.cmb_category.addItems(
            ["All", "Snake Skins", "Food Skins", "Themes", "Neon Effects", "Backgrounds", "Sound Packs", "Power-Ups"]
        )
        self.cmb_category.currentIndexChanged.connect(self.refresh)
        filter_row.addWidget(self.cmb_category)
        filter_row.addStretch()
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #00D9FF;")
        filter_row.addWidget(self.lbl_status)
        root.addLayout(filter_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("background: transparent;")
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setSpacing(8)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

    def refresh(self) -> None:
        user = self.settings.player_name
        prof = self.db.get_profile(user)
        unlocked = self.db.get_unlocked_items(user)
        inventory = self.db.get_powerup_inventory(user)
        self.lbl_coins.setText(f"Coins: {prof['coins']}")

        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        cat = self.cmb_category.currentText()
        for item in self.rewards.get_catalog():
            if cat != "All" and item.category != cat:
                continue
            self.list_layout.addWidget(self._make_item_row(item, unlocked, inventory))
        self.list_layout.addStretch()

    def _make_item_row(
        self,
        item: ShopItem,
        unlocked: set[str],
        inventory: dict[str, int],
    ) -> QFrame:
        row = QFrame()
        row.setStyleSheet(
            "QFrame { background-color: rgba(30, 33, 40, 200); border: 1px solid #2D323E; border-radius: 8px; }"
        )
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 8, 10, 8)

        info = QVBoxLayout()
        name_lbl = QLabel(f"[{item.category}]  {item.name}")
        name_lbl.setStyleSheet("font-weight: bold; border: none; background: transparent;")
        desc_lbl = QLabel(item.description)
        desc_lbl.setObjectName("MutedLabel")
        desc_lbl.setStyleSheet("border: none; background: transparent;")
        info.addWidget(name_lbl)
        info.addWidget(desc_lbl)
        lay.addLayout(info, 1)

        is_unlocked = item.item_id in unlocked
        if item.powerup_id is not None:
            qty = inventory.get(item.powerup_id, 0)
            btn_text = f"Buy +1 ({item.price}c)" if is_unlocked else f"Unlock ({item.price}c)"
            qty_lbl = QLabel(f"Owned: x{qty}")
            qty_lbl.setStyleSheet("color: #39FF14; border: none; background: transparent;")
            lay.addWidget(qty_lbl)
            btn = QPushButton(btn_text)
            btn.setObjectName("PrimaryBtn")
            btn.clicked.connect(lambda _=False, it=item: self._buy(it))
            lay.addWidget(btn)
        elif is_unlocked:
            equipped = (
                item.setting_key is not None
                and getattr(self.settings, item.setting_key, None) == item.setting_value
            )
            btn = QPushButton("Equipped" if equipped else "Equip")
            btn.setEnabled(not equipped)
            if not equipped:
                btn.setObjectName("PrimaryBtn")
                btn.clicked.connect(lambda _=False, it=item: self._equip(it))
            lay.addWidget(btn)
        else:
            btn = QPushButton(f"Buy ({item.price}c)")
            btn.setObjectName("PrimaryBtn")
            btn.clicked.connect(lambda _=False, it=item: self._buy(it))
            lay.addWidget(btn)

        return row

    def _buy(self, item: ShopItem) -> None:
        ok, msg = self.rewards.purchase_item(self.settings.player_name, item.item_id)
        self.lbl_status.setText(msg)
        if ok and item.setting_key and item.setting_value:
            self.on_equip_setting(item.setting_key, item.setting_value)
        if ok and item.powerup_id:
            self.on_inventory_changed()
        self.refresh()

    def _equip(self, item: ShopItem) -> None:
        if item.setting_key and item.setting_value:
            self.on_equip_setting(item.setting_key, item.setting_value)
            self.lbl_status.setText(f"Equipped {item.name}")
            self.refresh()
