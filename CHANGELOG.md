# Changelog — `Pokemon-Battle-Android`

## [2.3.0] - 2027-01-02
- Added `DISPLAY: IMMERSIVE / FIT` edge-to-edge canvas setting with cover-scaled arena background and Android `DisplayCutout` safe-area insets.
- Overhauled all menus, settings, pause, victory/game-over cards, buttons, and social icons to a bright sunlit sky/white/meadow palette (removed forced gold & dark navy).

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Complete version control & release governance (`.gitignore`, `.gitattributes`, `VERSIONING.md`, `CONTRIBUTING.md`, `CHANGELOG.md`).

## [2.2.0] - 2026-12-30

### Added & Changed
- Rebuilt player battle action controls into compact, glossy 3D tactile 2x2 stadium tiles (`ATTACK`, `HEAL`, `SWITCH`, `ESCAPE`), elemental attack sub-labels, pressed-sink feedback, and click SFX without overlapping monsters or attack VFX.
- Added seamless sunlit sky-to-meadow gradient outer wings with gold hairline dividers around the centered `1280x720` arena (zero black bars).

## [2.1.0] - 2026-12-30

### Changed & Added
- Added glossy top sheen + pressed cached states to sunlit-arena buttons
- Added UI `click.ogg` SFX and `success.wav` victory fanfare

### Fixed (CI)
- Replaced missing `curl`/`unzip` with Python stdlib `urllib.request` + `zipfile` in `.github/workflows/build.yml` for reliable automated itch.io deploys inside `kivy/buildozer:latest`.

## [2.0.0] - 2026-12-29

### Added
- Fixed 15→62.5 FPS battle & 254→19 ms menu performance
- Crisp drawn white floor ellipse & bespoke social badges

## [1.0.0]

- Initial Android port packaged with Buildozer + `pygame-ce`.
