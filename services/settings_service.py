"""JSON-backed persistence for application settings."""

from __future__ import annotations

import json
from pathlib import Path

from config.settings import AppSettings, get_data_dir


class SettingsService:
    """Loads and saves AppSettings to a local JSON file."""

    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or (get_data_dir() / "settings.json")
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings = self.load()

    def load(self) -> AppSettings:
        if not self.config_path.exists():
            defaults = AppSettings()
            self.save(defaults)
            return defaults
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return AppSettings.from_dict(raw)
        except (OSError, json.JSONDecodeError):
            pass
        return AppSettings()

    def save(self, settings: AppSettings | None = None) -> None:
        if settings is not None:
            self.settings = settings
        self.config_path.write_text(
            json.dumps(self.settings.to_dict(), indent=2),
            encoding="utf-8",
        )

    def reset_to_defaults(self) -> AppSettings:
        self.settings = AppSettings()
        self.save(self.settings)
        return self.settings
