# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added

- `AGENTS.md`: project overview for AI coding agents (how to run, test and build; architecture; conventions; known issues)

## [v1.3.0 World Update] - 2026-12-09

### Added

- Sneeze action
- Random actions launcher
- Context Menu whenever the users right-click
- Kill Miku action
- Settings panel in the context menu (character, FPS, always on top, movement speeds, random sneezes)
- Linux support (X11 / XWayland): active-window tracking and a transparent background through the X Shape extension
- `scripts/build.sh` to build on Linux
- Speech bubbles with random phrases (white bubble, cyan border). Phrases are defined per character in `character.json` (`"phrases"`), and the interval can be changed in Settings
- Miku reacts when clicked: she plays the character's `reaction` animation if `character.json` defines one (with `"loop": 1`), otherwise she does a little hop
- Random walks: from time to time Miku strolls along the active window, changing direction or stopping at random, and keeps a margin so she never leaves it. The interval can be changed in Settings
- Several characters at once: right-click a character and choose **Spawn** to add another one next to it. **Kill** removes only that character, **Kill all** removes every one, and MikuPet closes when the last one is gone. Each character moves, talks and acts on its own
- "Characters at startup" setting (1 – 10, default 1)
- Falling leeks: from time to time a leek falls from the top of the active window (never more leeks than characters). Miku is surprised when it falls, walks to it once it lands on her ground and eats it. Default `surprise` and `eat` animations for Miku; uneaten leeks disappear after 2 minutes. "Falling leeks" and its interval can be changed in Settings

### Changed

- Settings are validated and saved to `data/config.json`; changes apply immediately
- Walk, climb and fall speeds are now read from the configuration instead of being hardcoded
- Random actions (sneezing, talking, walking) never overlap, and Miku rests for 2 s between them
- The detailed event log now follows the `debug` setting
- The project now models a world: `source/world/` spawns and removes entities (characters now, objects later). Each entity gets its own event bus, so its systems stay independent while world events (engine ticks, config, active window) reach all of them
- On Linux, opening one character's menu no longer makes the other characters fall to the bottom of the screen

### Fixed

- Miku no longer flies off the top of the screen when there is briefly no active window (for example, when opening or closing the right-click menu)
- The engine loop now honors the configured FPS
- An incompletely extracted release now shows a clear message instead of a `_tkinter` / `Tk data directory not found` traceback
- Startup and runtime errors are saved to `data/crash.log` and shown in a message box, since the executable has no console

## [v1.1.0 Bloom Update] - 2026-08-07

### Added

- Standalone executable support.
- PowerShell build script for creating releases.
- Executable icon.
- New file system management system for handling development and packaged environments.

### Changed

- Reworked file loading to support both source execution and executable versions.
- Assets and data are now stored outside the executable for easier customization.
- Improved internal project organization.

### Fixed

- Fixed issues caused by missing or incorrect file paths when running outside the development environment.
- Improved stability when launching MikuPet as an executable.

## [v1.1.0 Rebirth Update] - 2026-08-05

### Added

- Logger system
- Event system
- Engine system
- Configurable FPS system

### Changed

- Rebuilt most of the application's internal architecture. (Thank you for wait!!)
- Internal render system
- How walk works internally
- How gravity works internally
- How animation works internally

### Fixed

- Fixed a critical error that cause MikuPet didn't work

### Removed

- Temporary console commands from the legacy implementation.

---

## [v1.0.0] - 2025-07-26

### Added

- Follows the active window around your desktop.
- Drag her around with your mouse.
- Respond to simple text commands.
- Super lightweight and made with love.
