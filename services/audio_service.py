"""Lightweight offline retro audio synthesizer & player using Qt Multimedia / QSoundEffect."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect

from config.settings import AppSettings, get_assets_dir


def _write_wav(path: Path, freq_hz: float, duration_ms: int, end_freq_hz: float | None = None, waveform: str = "square") -> None:
    """Generate a clean retro WAV sound effect with fade-out envelope."""
    sample_rate = 22050
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    end_f = end_freq_hz if end_freq_hz is not None else freq_hz
    path.parent.mkdir(parents=True, exist_ok=True)

    frames = bytearray()
    phase = 0.0
    for i in range(num_samples):
        t = i / max(1, num_samples - 1)
        freq = freq_hz + (end_f - freq_hz) * t
        phase += 2.0 * math.pi * freq / sample_rate
        env = max(0.0, 1.0 - t) * 0.35
        if waveform == "sine":
            val = math.sin(phase)
        elif waveform == "triangle":
            val = 2.0 * abs(2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
        else:
            val = 1.0 if math.sin(phase) >= 0 else -1.0
        sample = int(max(-1.0, min(1.0, val * env)) * 32767)
        frames.extend(struct.pack("<h", sample))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def ensure_default_sounds(sounds_dir: Path) -> None:
    """Create lightweight retro WAV sound effects if not present."""
    specs = {
        "eat.wav": (520.0, 85, 880.0, "square"),
        "powerup.wav": (440.0, 180, 1040.0, "triangle"),
        "gameover.wav": (320.0, 320, 110.0, "square"),
        "click.wav": (700.0, 40, 500.0, "sine"),
        "shield.wav": (600.0, 140, 300.0, "triangle"),
    }
    for filename, args in specs.items():
        target = sounds_dir / filename
        if not target.exists():
            _write_wav(target, *args)


class AudioService:
    """Manages non-blocking sound effects with volume and mute controls."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self.sounds_dir = get_assets_dir() / "sounds"
        ensure_default_sounds(self.sounds_dir)
        self._effects: dict[str, QSoundEffect] = {}
        self._load_effects()

    def _load_effects(self) -> None:
        for name in ("eat", "powerup", "gameover", "click", "shield"):
            wav_path = self.sounds_dir / f"{name}.wav"
            if wav_path.exists():
                eff = QSoundEffect()
                eff.setSource(QUrl.fromLocalFile(str(wav_path)))
                self._effects[name] = eff
        self.apply_settings(self.settings)

    def apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        vol = 0.0 if (settings.muted or not settings.sfx_enabled) else max(0.0, min(1.0, settings.master_volume))
        for eff in self._effects.values():
            eff.setVolume(vol)

    def play(self, name: str) -> None:
        if self.settings.muted or not self.settings.sfx_enabled:
            return
        eff = self._effects.get(name)
        if eff is not None:
            eff.play()
