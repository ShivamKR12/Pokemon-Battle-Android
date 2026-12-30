<p align="center">
  <img src="store_assets/banners/github_banner_1280x480.png" alt="Pokemon Battle (Monster Battle) Banner" width="100%"/>
</p>

<h1 align="center">Pokemon Battle (Monster Battle)</h1>
<p align="center"><b>Choose Your Squad. Master Every Element.</b></p>

<p align="center">
  <a href="https://shivamkr12.itch.io/monster-battle"><img src="https://img.shields.io/badge/Download_on-itch.io-FA5C5C?style=for-the-badge&logo=itchdotio&logoColor=white" alt="itch.io"/></a>
  <a href="https://shivamkr12.itch.io/"><img src="https://img.shields.io/badge/More_Games-shivamkr12.itch.io-222222?style=for-the-badge&logo=itchdotio&logoColor=FA5C5C" alt="More Games"/></a>
  <a href="https://github.com/ShivamKR12/Pokemon-Battle-Android/releases"><img src="https://img.shields.io/github/v/release/ShivamKR12/Pokemon-Battle-Android?style=for-the-badge&label=APK" alt="Latest Release"/></a>
  <img src="https://img.shields.io/badge/Built_with-pygame--ce_2.5.7-4B8BBE?style=for-the-badge&logo=python&logoColor=white" alt="pygame-ce"/>
</p>

**Available Platforms:** Android & Desktop (Windows / Linux / macOS)

> **Unsigned Desktop Build Notice:** Desktop builds are unsigned — Windows/macOS/Linux may warn before launching. Choose **More info → Run anyway**, or inspect the source code on GitHub.

## Gameplay Preview

<p align="center">
  <img src="store_assets/gifs/gameplay.gif" alt="Pokemon Battle (Monster Battle) Gameplay GIF" width="520"/>
</p>

## Screenshots

<table><tr><td align="center"><img src="store_assets/screenshots/01_menu.png" width="220" alt="Menu"/><br/><sub>Menu</sub></td><td align="center"><img src="store_assets/screenshots/02_settings.png" width="220" alt="Settings"/><br/><sub>Settings</sub></td><td align="center"><img src="store_assets/screenshots/03_gameplay_1.png" width="220" alt="Gameplay 1"/><br/><sub>Gameplay 1</sub></td><td align="center"><img src="store_assets/screenshots/04_gameplay_2.png" width="220" alt="Gameplay 2"/><br/><sub>Gameplay 2</sub></td></tr></table>

## Features

- Locked **60+ FPS** turn-based elemental combat (`fire`, `water`, `plant`) with crisp attack animations
- Cached pressed + unpressed glossy 3D sunlit-arena buttons (`v2.1.0`) with UI `click.ogg` & `success.wav` victory fanfare
- Pre-baked dimmed menu/settings backdrops & crisp RLE-cached pause pill
- Persistent settings for **SOUND ON/OFF** and **Rounds to Win (3 / 5 / 7)**

## Controls

Tap battle action buttons to attack, heal, switch, or escape. Tap **PAUSE** (top-left) or **Back** anytime.

## Build from Source

Built automatically via GitHub Actions with **Buildozer + custom `pygame-ce 2.5.7` recipe + 2-tier caching** (~2–3 min per cached push).

```bash
pip install buildozer
buildozer -v android debug
```

## Version Control & Contributing

- [`VERSIONING.md`](VERSIONING.md) — complete SemVer, branching, commit, secret hygiene, and release rules
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — pull request & local verification workflow
- [`CHANGELOG.md`](CHANGELOG.md) — release history (`v2.1.0`, `v2.0.0`, `v1.0.0`)

## More Games & Source

- Play all games: [shivamkr12.itch.io](https://shivamkr12.itch.io/)
- This game on itch.io: [https://shivamkr12.itch.io/monster-battle](https://shivamkr12.itch.io/monster-battle)
- GitHub repository: [https://github.com/ShivamKR12/Pokemon-Battle-Android](https://github.com/ShivamKR12/Pokemon-Battle-Android)
