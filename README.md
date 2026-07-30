# Zone Survival 🎮

A mini battle-royale game built in Python + Pygame — inspired by BGMI's
zone-shrink survival concept. Runs fully offline once dependencies are
installed. No downloads, no internet required to play.

## Why this project?

Built to enjoy a quick game without eating up laptop storage the way big
mobile/PC games do. Everything here — code, graphics, and even sound — is
generated locally. No game assets, no downloads beyond two small Python
libraries.

## Features

- 🗺️ Grid-based map with a shrinking safe zone (just like BR games)
- 🔫 Multiple weapons — Pistol, Shotgun, Sniper — each with different damage/range
- 🩹 Medkits to heal
- 📦 Lootboxes with random rewards
- 🤖 Multiple AI bots that hunt you and react to the shrinking zone
- 🔊 Sound effects — all synthesized in code, zero audio files
- 🏆 Live kill counter and survival timer
- 🎨 Colored 2D graphics via Pygame

## Setup

Requires Python 3.10+ and two libraries:

```bash
pip install pygame numpy
```

## Run

```bash
python zone_survival_graphics.py
```

(On some systems use `python3` instead of `python`.)

## Controls

| Key | Action |
|-----|--------|
| W / A / S / D or Arrow keys | Move (also sets facing direction) |
| SPACE | Fire equipped weapon in the direction you're facing |
| R | Restart after game over |
| ESC | Quit |

## How to play

- Walk over weapon crates to switch weapons.
- Walk over medkits to heal.
- Walk over lootboxes for a random weapon or a big heal.
- The blue-bordered safe zone shrinks over time — staying in the
  red-tinted danger area damages you every second.
- Eliminate all bots (or be the last one standing) to win.

## Tech

- Python 3
- Pygame (rendering, input, audio playback)
- NumPy (procedural sound wave generation)

## Roadmap / ideas

- [ ] Inventory system (carry multiple weapons, switch with number keys)
- [ ] Bigger map with obstacles/cover
- [ ] Difficulty levels
- [ ] Multiple game modes

## Author

Shatakshi
