# NeonSnake Desktop — Python Edition

A lightweight, borderless floating desktop Snake arcade widget built with **Python 3.12+**, **PySide6**, **SQLite3**, and **PyInstaller**.

## Features

- **Borderless Floating Desktop Window**: Frameless (`Qt.FramelessWindowHint`) and translucent (`Qt.WA_TranslucentBackground`) with always-on-top toggle, mouse dragging, 8-way edge/corner resizing, custom minimize/hide-to-tray/close controls, and persistent geometry.
- **Dynamic Edge-Sensitive Settings Visibility**: Top controls stay unobtrusive at low opacity during gameplay and smoothly fade in with `QPropertyAnimation` when the cursor approaches the window edges or corners.
- **Snake Game Engine**: Fixed-step timer loop with WASD + Arrow keys, 4 difficulty modes (`Easy`, `Normal`, `Hard`, `Insane`), progressive speed scaling, wrap-around portal mode, and personal best tracking.
- **7 Unlockable Power-Ups**: Speed Boost, Slow Motion, Shield, Magnet, Double Score, Ghost Mode, and Extra Life — with grid spawning, duration countdowns, cooldowns, and a `[1-7]` quick-use inventory bar.
- **Offline Leaderboard & Profile**: Local SQLite3 database storing Top 10 / Top 100 rankings, player history, achievements, and JSON backup export/import.
- **Offline Reward Shop**: Earn virtual coins in-game and unlock Snake skins, Food skins, Arcade themes, Neon effects, Backgrounds, Sound packs, and Power-Ups.

## Installation & Running

```bash
git clone YOUR_GITHUB_REPOSITORY
cd NeonSnake

python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt

python main.py
```

## Building a Standalone Windows Executable

```bash
pyinstaller --noconfirm --onefile --windowed --name NeonSnake main.py
```

Or using the included spec file (bundles `assets/`):

```bash
pyinstaller --noconfirm NeonSnake.spec
```

The portable executable will be generated at `dist/NeonSnake.exe`.

## Controls

| Action | Default Keys |
|---|---|
| Move | `W A S D` or `Arrow Keys` |
| Pause / Resume | `Space` |
| Restart | `R` |
| Activate Inventory Power-Up | `1` – `7` (or click slot) |
| Back to Game (from panels) | `Esc` |
