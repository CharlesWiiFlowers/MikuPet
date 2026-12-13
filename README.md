# 🎵 MikuPet - Your Desktop Diva Companion

A small virtual desktop companion inspired by Hatsune Miku.
She follows your active window, walks around your desktop, and keeps you company while you work or code.

## 📸 Preview

MikuPet in action:

<div align="center">
  <img src="./public/media/example_0.gif" alt="MikuPet Demo" width="350"/>
  <img src="./public/media/example_1.gif" alt="Miku Walking" width="350"/>
  <img src="./public/media/example_2.gif" alt="Miku Walking Left" width="350"/>
  <p>Note: Media sources are from release v1.0.0</p>
</div>

## Table of Contents

* [Features](#features)
* [Quick Setup](#quick-setup)
* [Usage](#usage)
* [Building from Source](#building-from-source)
* [Built With](#built-with)
* [Architecture](#architecture)
* [Contributing](#contributing)
* [Credits](#credits)

---

## ✨ Features

* Follows the active window around your desktop.
* Walks automatically across window boundaries.
* Drag Miku around with your mouse.
* Spawn several characters at once; each one acts on its own.
* Leeks fall from time to time, and Miku walks over to eat them.
* Says random phrases in speech bubbles; each character has its own phrases.
* Reacts when you click her.
* Settings panel in the right-click menu.
* Runs on Windows and Linux (X11 / XWayland).
* Animated sprite system with customizable characters.
* Lightweight desktop companion built with Python.
* Modular architecture designed for future extensions.

---

## 🚀 Quick Setup

> [!NOTE]
> MikuPet supports Windows and Linux (X11, or Wayland through XWayland). The release download is for Windows; on Linux, run it from source (see [Linux](#-linux) below).

The easiest way to use MikuPet is by downloading the latest release.

### 1. Download MikuPet

Go to the [Releases section](https://github.com/charleswiiflowers/MikuPet/releases) and download the latest `MikuPet.zip`.

Extract **the whole zip** anywhere on your computer (right-click → **Extract All**). Don't run `MikuPet.exe` from inside the zip.

The folder should contain:

```text
MikuPet.exe
_internal/
assets/
```

The `data/` folder is created automatically the first time MikuPet runs.

To check your download, compare the SHA-256 shown next to `MikuPet.zip` on the Releases page with:

```powershell
Get-FileHash .\MikuPet.zip -Algorithm SHA256
```

### 2. Run MikuPet

Execute:

```text
MikuPet.exe
```

MikuPet will appear on your desktop and start following your active window.

### Troubleshooting

* **Windows SmartScreen warning:** MikuPet isn't code-signed, so Windows may warn you about it as a new app. If you downloaded it from the official Releases page, choose **More info → Run anyway**.
* **"Some of its files are missing or damaged" / `_tkinter` / `Tk data directory not found`:** the zip wasn't fully extracted, or your antivirus quarantined some files. Extract the whole zip again, keep `MikuPet.exe` next to its `_internal` and `assets` folders, and check your antivirus quarantine.
* **Unexpected errors:** details are saved to `data/crash.log`. Please attach that file when you [report an issue](https://github.com/charleswiiflowers/MikuPet/issues).

---

### 🐧 Linux

MikuPet needs Python 3.10+ with Tkinter and an X11 session (on Wayland, Tk runs through XWayland). For example, on Debian/Ubuntu:

```bash
sudo apt install python3-tk
git clone https://github.com/charleswiiflowers/MikuPet.git
cd MikuPet
python3 source/main.py
```

On Linux, MikuPet follows the active window using the window manager's standard properties (`_NET_ACTIVE_WINDOW`). It removes the background with the X Shape extension, so it works with or without a compositor.

---

## Usage

After launching MikuPet, she will appear on your desktop and start her little desktop adventure:

* Miku will follow the active window.
* You can drag her around with your mouse.
* Right-click a character and choose **Spawn** to add another one next to her (up to 10). **Kill** removes only the character you right-clicked, **Kill all** removes all of them, and MikuPet closes when the last one is gone.
* From time to time a leek falls from the top of the active window. Miku is surprised, walks over to it and eats it; with several characters, only one goes for each leek. There are never more leeks than characters, and a leek nobody eats disappears after 2 minutes. The surprise and eating animations are the `surprise` and `eat` entries in the character's `character.json` (Miku ships with default frames in `sprites/surprise.png` and `sprites/eat.png`); a character without them skips the surprise and eats without an animation.
* Click her and she reacts.
* Every now and then she says something in a speech bubble. Click the bubble to close it.
* Right-click her to open the menu: **Settings** and **Kill**.
* Her animations and behaviors are managed automatically.

### ⚙️ Settings

Right-click Miku and choose **Settings** to configure her. Changes apply immediately and are saved automatically.

| Category  | Setting                  | Default | Range / values                     |
|-----------|--------------------------|---------|------------------------------------|
| General   | Character                | `miku`  | Folders in `assets/characters/`    |
| General   | Characters at startup    | `1`     | 1 – 10                             |
| Rendering | Frame rate (FPS)         | `60`    | 10 – 144                           |
| Rendering | Always on top            | On      | On / Off                           |
| Behavior  | Walk speed               | `5`     | 1 – 30 (pixels per frame)          |
| Behavior  | Climb speed              | `5`     | 1 – 30 (pixels per frame)          |
| Behavior  | Fall speed               | `10`    | 1 – 50 (pixels per frame)          |
| Behavior  | Random sneezes           | On      | On / Off                           |
| Behavior  | Sneeze min. interval (s) | `10`    | 1 – 3600                           |
| Behavior  | Sneeze max. interval (s) | `90`    | 1 – 3600                           |
| Behavior  | Random walks             | On      | On / Off                           |
| Behavior  | Walk min. interval (s)   | `15`    | 1 – 3600                           |
| Behavior  | Walk max. interval (s)   | `60`    | 1 – 3600                           |
| Behavior  | Falling leeks            | On      | On / Off                           |
| Behavior  | Leek min. interval (s)   | `20`    | 5 – 3600                           |
| Behavior  | Leek max. interval (s)   | `200`   | 5 – 3600                           |
| Behavior  | Random phrases           | On      | On / Off                           |
| Behavior  | Phrase min. interval (s) | `30`    | 5 – 3600                           |
| Behavior  | Phrase max. interval (s) | `120`   | 5 – 3600                           |

Settings are stored in `data/config.json` (next to `MikuPet.exe`, or in the project root when running from source).
Missing values are filled with defaults, out-of-range numbers are clamped, and invalid values are replaced with their defaults.

### 🎭 Character phrases and reactions

Phrases and the click reaction belong to each character, so they live in its `assets/characters/<name>/character.json`:

```json
{
    "name": "Hatsune Miku",
    "phrases": [
        "Miku Miku ni shite ageru! ♪",
        "Don't forget to take a break!"
    ],
    "animations": {
        "reaction": {
            "file": "sprites/reaction.png",
            "metadata": "metadata/reaction.json",
            "fps": 9,
            "loop": 1,
            "padding": [8, 5]
        }
    }
}
```

* `phrases` is optional. A character without it doesn't talk.
* `reaction` is an optional animation played when the character is clicked. Use `"loop": 1` so it goes back to idle when it ends. Without it, the character does a little hop.

---

## 🛠️ Building from Source

If you want to build MikuPet yourself, make sure you have Python 3 installed.

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Then run the build script:

```powershell
.\scripts\build.ps1
```

On Linux, use `./scripts/build.sh` and copy `assets/` next to the generated executable.

The script will create the executable using PyInstaller.

To run the automated tests (Python 3.12+ with Tkinter):

```bash
python -m unittest discover -s tests
```

The generated executable is designed to work with external folders:

```text
MikuPet.exe
assets/
data/
```

Assets and configuration files are intentionally kept outside the executable to make customization and future extensions easier.

---

## Built With

* Python 3
* Tkinter
* PyInstaller
* Pixel Art Sprites
* LibreSprite (for sprite editing and organization)

---

## 🧩 Architecture

MikuPet was rebuilt with a modular internal architecture.

The current version includes:

* Event-driven communication system.
* A world (`source/world/`) that spawns and removes entities. Each character is an entity with its own event bus and systems; world-wide events (engine ticks, configuration, active window) are relayed to every entity. Objects will use the same system.
* Engine update loop.
* Configurable systems.
* Character state management.
* Independent rendering and animation systems.
* External asset loading system.

The goal is to make MikuPet easier to extend with new behaviors, characters, and features.

---

## 🤝 Contributing

Contributions are welcome!

If you want to improve MikuPet, feel free to open an issue or submit a pull request.

[AGENTS.md](AGENTS.md) summarizes how to run and test MikuPet and how the code is organized (the event bus, the world and its entities, configuration, character packs and the platform layer). It is written for AI coding agents, but it's a quick tour for anyone.

All contributions will be reviewed before merging.

Some especially valuable contributions would be:

* Adding macOS support.
* Improving cross-platform compatibility.
* Adding new characters or animations.
* Improving internal systems.

---

## 💙 Credits

* Created with love by [Charles Flowers](https://charleswiiflowers.github.io/)

* Character assets by **BYP Studio** and **Chaim Videogames** for *Miku 'n Pop*.
  Source: [The VG Resource](https://www.spriters-resource.com/pc_computer/mikunpop/sheet/46493/)

* Inspired by classic desktop pets such as Shimeji.

---

## 🎵 Thank You

Thanks for checking out MikuPet!

I hope this little desktop companion brings some fun to your workspace and makes your coding sessions a little more enjoyable.

> Life is a melody you compose at your own tempo.
