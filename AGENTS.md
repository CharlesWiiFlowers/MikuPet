# AGENTS.md — MikuPet for AI agents

This file is meant to save you from reading the whole repo. It covers what MikuPet is, how to run and test it, how the code is laid out, and the rules and gotchas that are not obvious from the code.

## What it is

MikuPet is a desktop companion written in Python + Tkinter (no other runtime dependencies). Characters (Hatsune Miku by default) stand on the bottom edge of the **active window**, follow it as it moves, and walk back into it if they end up outside. You can drag them with the mouse. On their own they sneeze, talk in speech bubbles, take random strolls, react to clicks and eat leeks that fall from the top of the window. Several characters can live on the desktop at once. Settings are in the right-click menu.

- Platforms: **Windows** (Win32 via `ctypes`) and **Linux X11 / XWayland** (Xlib + XShape via `ctypes`). There is no macOS or native Wayland backend.
- The Python code lives in `source/`; imports are relative to `source/` (e.g. `from core.events.event_bus import EventBus`).
- Code, comments and docs are in English (a few legacy comments are in Spanish).

## Run, test, build

```bash
# Run (from the repo root; needs Python 3.10+ with Tkinter; on Linux, an X11 or XWayland session)
python source/main.py

# Tests: unittest only, no pytest. They need Tk and a display (DISPLAY=:0 on Linux).
python -m unittest discover -s tests
python -m unittest discover -s tests -p test_leek.py      # a single file

# Build (PyInstaller, --onedir --windowed)
./scripts/build.ps1     # Windows; adds the icon and scripts/pyi_rth_install_check.py
./scripts/build.sh      # Linux; copy assets/ next to dist/MikuPet/MikuPet afterwards
```

- `requirements.txt` only lists build tooling (PyInstaller). The app itself uses only the standard library.
- If `import tkinter` fails, the interpreter has no Tk; use one that has it (e.g. a python.org or uv-managed CPython). There is no CI that runs the tests: run them yourself.
- Runtime files go to `data/` next to the project root (or next to the exe when frozen; see `core/file_system.py`):
  - `config.json`: user settings
  - `events.log` and `detailed_events.log`: debug logs
  - `crash.log`: errors

  All of them are git-ignored, so don't commit them.
- To stop a running instance on Linux, use `pkill -f "[p]ython.* source/main"`. A plain `pkill -f source/main.py` also matches and kills your own shell.

## Layout

```text
source/
  main.py                  bootstrap: EventBus, Config, Logger, Engine, World, WindowSystem; config.load(); engine.start()
  core/
    engine.py              fixed-FPS loop: ENGINE_PRE_UPDATE -> ENGINE_UPDATE -> ENGINE_RENDER, then sleep
    events/event_bus.py    on / off / on_all / emit
    events/event_types.py  every event name (string constants)
    events/events.py       Event dataclass (event_type, data, timestamp, source)
    character.py           Character state (position, size, flags, animation_name)
    config.py              Config: DEFAULT_CONFIG, SETTINGS schema, RANGES, validation, persistence
    file_system.py         FileSystem.root()/assets()/data() (works for source and frozen exe)
  world/
    world.py               World: owns entities, hidden Tk root, spawn/despawn, startup characters
    entity.py              Entity base: own EventBus + event relays to/from the world bus
    character_entity.py    CharacterEntity: builds one character with all its systems
    object_entity.py       LeekEntity (kind "object", name "leek")
    object_spawner.py      ObjectSpawner: drops leeks at random intervals
  actions/                 behaviors, one class per behavior, each subscribed to the entity bus
    gravity.py             falls to window bottom (ground = bottom - 100, see Issue #14)
    walk_up.py             climbs when below the window bottom
    auto_walk.py           walks back inside the window's horizontal bounds
    drag.py                follows the mouse while dragging
    click_reaction.py      "reaction" animation if the pack has one, otherwise a small hop
    eat_leek.py            surprise -> walk to leek -> eat
    random/start_random_action.py   RandomActions: schedules sneeze / walk with separate timers
    random/random_walk.py           RandomWalk: stroll inside the window with a 20 px margin
  objects/                 plain state + physics for non-character things
    object.py, leek.py, loaders/leek_loader.py
  render/
    renderer.py            per-character Toplevel window, mouse/focus bindings, positioning
    object_renderer.py     per-object Toplevel window
    asset_loader.py        reads assets/characters/<name>/character.json + spritesheets
    sprite_sheet.py        splits a LibreSprite sheet into PhotoImage frames
    sprite.py              per-animation fps / loop / padding lookup
    animation.py           frame stepping; ends one-shot animations and returns to idle
  UI/
    context_menu.py        right-click menu: Spawn, Kill, Kill all, Settings (generated from Config.SETTINGS)
    speech_bubble.py       random phrases (white bubble, cyan border)
  systems/
    window_system.py       polls the active window every frame, emits WINDOW_STATE_UPDATED on change
    monitor_bounds.py      work_area() of the monitor under a point (Windows; full screen elsewhere)
    platform/Windows/      get_active_window.py, get_monitors.py
    platform/Linux/        xlib.py (ctypes Xlib), get_active_window.py, window_shape.py (XShape masks)
    platform/focus.py      force_focus(): real X input focus for override-redirect windows
    monitor_system.py, monitor_info.py   legacy / unused
  utils/
    logger.py              logs every event of every bus to data/*.log
    crash_report.py        guard() and the Tk callback handler -> data/crash.log + message box
  voice/                   empty placeholder
assets/
  characters/<name>/character.json, sprites/*.png, metadata/*.json
  objects/leek.png
  icons/miku.ico
tests/                     unittest; helpers.py has TempRootTestCase
scripts/                   build.ps1, build.sh, pyi_rth_install_check.py
```

## Runtime model

### Event bus

Modules don't call each other; they communicate through `EventBus` (`core/events/event_bus.py`).
- `bus.on(name, cb)` subscribes; `bus.off(name, cb)` unsubscribes; `bus.on_all(cb)` sees every event (used by the Logger).
- `bus.emit(name, data=None, source=None)`. Callbacks get an `Event` with `.event_type`, `.data`, `.source` and `.timestamp`.
- **`emit` returns immediately when the event has no `on` listener**, and then `on_all` listeners don't see it either. In tests, register `bus.on(name, ...)` instead of relying only on `on_all` or `TempRootTestCase.emitted()`.
- Delivery is synchronous, in subscription order. It iterates over a copy of the listener list, so a callback can (un)subscribe while an event is being delivered.
- Conventions:
  - Config events pass the `Config` object as `source`; read it with `event.source.get_value("a.b")`.
  - `WINDOW_STATE_UPDATED.data` is `{"left", "top", "right", "bottom", "pid"}`.
  - Errors are `EVENT_ERROR` with `data={"error": msg}`.
- Every event name lives in `core/events/event_types.py`. Add new ones there.

### Frame loop

`Engine.start()` is a blocking `while` loop at `config["fps"]` (default 60). Each frame:

1. **`ENGINE_PRE_UPDATE`**
   - `WindowSystem` reads the active window and emits `WINDOW_STATE_UPDATED` when it changes.
   - `Character._pre_update`: while dragging, it forces the `dragging` animation and cancels the current action. It also records `last_busy_at`.
   - `RandomActions` decides which action is due.
2. **`ENGINE_UPDATE`**: the behaviors in `actions/` move `character.position`.
3. **`ENGINE_RENDER`**
   - `Animation` advances frames and emits `EVENT_SPRITE_FRAME_CHANGED`.
   - `Renderer` sets the window geometry and calls `root.update()`, so Tk events are processed here. There is no `mainloop()`.

`EVENT_ACTION_REQUESTED_KILL` on the world bus stops the loop.

### World and entities

`World` is the environment and it owns everything that lives on the desktop.
- It creates one hidden `tk.Tk()` root; every character and object window is a `tk.Toplevel` of it. Never create another `tk.Tk()`.
- It holds `entities` and provides `entities_of(kind)`, `entities_of_name(name)`, `spawn_character(character_name=None, position=None)` (at most `MAX_CHARACTERS = 10`), `spawn_leek(position)`, `despawn(entity)` and `despawn_all()`.
- On the first `EVENT_CONFIG_LOADED` it spawns `startup_characters` characters, 120 px apart.
- `_add()` brings a new entity up to date: it replays the current config and window state to it, attaches the logger and emits `EVENT_ENTITY_SPAWNED` (with `data=entity`).
- When the last **character** is despawned, it emits `EVENT_ACTION_REQUESTED_KILL` on the world bus and the app exits. Despawning objects never closes the app.
- `World.has_focus()` is true while any character window or its menu has the focus. `WindowSystem` uses it: on X11, focusing a MikuPet window reports the desktop (pid 0), and that report is ignored so the other characters don't fall.

`Entity` (`world/entity.py`) gives each entity **its own `EventBus`** (`entity.bus`). Its systems therefore can't hear other entities' clicks, drags or animations.
- `RELAYED_DOWN` (world → entity):
  - engine ticks (`ENGINE_PRE_UPDATE`, `ENGINE_UPDATE`, `ENGINE_RENDER`)
  - `EVENT_CONFIG_LOADED`, `EVENT_CONFIG_UPDATE`
  - `WINDOW_STATE_UPDATED`
  - `EVENT_ENTITY_SPAWNED`, `EVENT_ENTITY_DESPAWNED`
- `RELAYED_UP` (entity → world):
  - `EVENT_CONFIG_CHANGE_REQUESTED`
  - `EVENT_SPAWN_REQUESTED` (with data `{"character", "x", "y"}`)
  - `EVENT_ACTION_REQUESTED_KILL_ALL`
- `EVENT_ACTION_REQUESTED_KILL` on an entity bus despawns **only that entity**.
- `destroy()` unsubscribes the relays. Subclasses also close their windows; `Renderer.destroy()` frees the XShape masks.

`CharacterEntity` (`kind = "character"`) wires up one character, all on its own bus:
- **State:** `Character`.
- **Actions:** `Gravity`, `AutoWalk`, `DragSystem`, `WalkUp`, `ClickReaction`, `RandomActions`, `RandomWalk`, `EatLeek`.
- **Render:** `AssetLoader`, `Sprite`, `Animation`, `Renderer`.
- **UI:** `ContextMenu`, `SpeechBubble`.
- `character_name=None` follows the `selected_character` setting. A name pins that pack, so spawned characters keep their pack when the setting changes.

`LeekEntity` (`kind = "object"`, `name = "leek"`) holds an `objects/leek.Leek` and an `ObjectRenderer`.
- Physics: it accelerates by 0.5 px/frame² up to 15 px/frame, until it reaches `window.bottom - height`. It falls again if a lower window becomes active.
- Claiming: `leek.claimed_by` is the character that is going for it.
- A leek nobody claims despawns after `LIFETIME = 120` s.

`ObjectSpawner` (World-level, `random_objects_spawn.leek`) drops a leek at a random x on the top edge of the active window, 20 px from the sides. There are never more leeks than characters; while that limit is reached, it retries every second.

**Interactions:**
- Entities find each other only through the World, e.g. `EatLeek(objects=lambda: world.entities_of("object"))`.
- Character↔character interaction is **intentionally not implemented yet**. Keep entities independent unless asked otherwise.
- To add one, give the behavior a World query callable, as `EatLeek` does; don't let entities hold references to each other.

### Character state and action exclusivity

`core/character.py` fields:
- `position {"x", "y"}` (top-left, in screen px), `width`, `height`. `width`/`height` are updated from the current frame.
- `has_focus`, `is_dragging`, `is_doing_an_action`, `is_talking`.
- `animation_name`, changed only via `change_animation()`, which emits `EVENT_CHARACTER_ANIMATION_CHANGED`.

Rules every behavior follows:
- **One action at a time.** Before starting, check `character.can_start_action()`: not busy, plus `ACTION_COOLDOWN = 2` s since the last busy frame. A behavior owns the character while `is_doing_an_action` is True.
- **One-shot animations** (`loop` > 0 in `character.json`) are ended by `Animation`, which sets the animation back to `idle` and `is_doing_an_action = False`. A behavior that sets an animation it doesn't end itself must not leave the flag stuck. When the asset pack changes, drop animations the new pack doesn't have (see `ClickReaction` and `EatLeek._on_assets_loaded`); otherwise `Sprite.get_animation_fps` raises `KeyError`.
- **Focus pauses physics.** While `has_focus` (being dragged, or the menu is open), Gravity, WalkUp and AutoWalk do nothing. Strolls and leek walks stop when dragging, focus, falling or a window change happens.
- **Interrupting.** `EVENT_ACTION_INTERRUPT_REQUESTED` asks interruptible actions to stop. Only `RandomWalk` is interruptible; `EatLeek` emits it when a leek falls.
- **Standing.** After a window change, Gravity waits 5 frames before falling. Behaviors that need her on the ground (`RandomWalk`, `EatLeek`) wait `STANDING_FRAMES = 10` frames with an unchanged `y`.
- **Horizontal limits.** `AutoWalk` keeps `left <= x <= right - (width + 8)`. Any walking you add must stay inside the same limits, or AutoWalk will push back every frame.

### Random actions

`RandomActions` keeps a separate countdown in seconds for each action in `random_actions` (today `sneeze` and `walk`):
- Counting is in seconds (`fps` frames each), so changing the FPS doesn't change the intervals.
- When an action is due and the character can start one, it picks randomly among the due actions.
- Sneeze plays the `sneeze` animation.
- Walk emits `EVENT_RANDOM_WALK_REQUESTED`. If `RandomWalk` refuses (falling, window too narrow...), the walk is retried 1 s later.
- `SpeechBubble` runs its own timer (`speech_bubbles.*`). It sets `is_talking` while the bubble is shown and pauses while the menu is open.

To add a random action: add it to `DEFAULT_CONFIG["random_actions"]`, to `SETTINGS`, to `RANGES`, and to the `actions` dict in `RandomActions._load_config`; then handle it in `_start_random_action`.

## Configuration (`core/config.py`)

- `DEFAULT_CONFIG` is the single source of defaults; `data/config.json` holds the user's values.
- On load, missing keys are merged in (migration) and every `SETTINGS` entry is validated:
  - out-of-range ints are clamped
  - invalid values go back to their default
  - `RANGES` pairs are enforced as min ≤ max
- Saving is atomic (a temporary file, then `os.replace`).
- `SETTINGS` is the schema: `{"key": "dotted.path", "type": "bool"|"int"|"choice", "min", "max", "category", "label"}`.
  - Entries with a `category` (`General`, `Rendering`, `Behavior`) appear automatically in the Settings panel of the right-click menu.
  - Entries without one (e.g. `debug`) are validated but hidden.
  - For `choice` settings, `Config.choices()` provides the options; `selected_character` lists the folders in `assets/characters/` that contain a `character.json`.
- **Reading:** listen to `EVENT_CONFIG_LOADED` and `EVENT_CONFIG_UPDATE`, then use `event.source.get_value("movement.walk_speed", default)`.
- **Changing:** emit `EVENT_CONFIG_CHANGE_REQUESTED` with `data={"key", "value"}`. `Config.set_value` validates, saves and emits `EVENT_CONFIG_UPDATE` with `data={"key", "value"}`. The UI never calls consumers directly.
- Current keys:
  - `selected_character`; `startup_characters` (1–10)
  - `debug`; `fps` (10–144); `always_on_top`
  - `movement.walk_speed`, `movement.climb_speed`, `movement.gravity`
  - `random_actions.{sneeze,walk}.{enabled,min,max}`
  - `speech_bubbles.{enabled,min,max}`
  - `random_objects_spawn.leek.{enabled,min,max}`
- When you add a setting, also document it in the Settings table in `README.md`.

## Character packs (`assets/characters/<name>/`)

`character.json`:

```json
{
  "name": "Hatsune Miku", "scale": 1.0, "version": "1.0", "author": "...",
  "phrases": ["..."],
  "animations": {
    "idle": {"file": "sprites/idle.png", "metadata": "metadata/idle.json", "fps": 9, "loop": -1, "padding": [8, 5]}
  }
}
```

- `loop`: `-1` loops forever; `N > 0` plays N times, then returns to `idle` and frees the character.
- `padding [x, y]`: offset of the window relative to `character.position`.
- `metadata/*.json` is LibreSprite/Aseprite "hash" JSON. Only the `frames.*.frame {x, y, w, h}` values are used, in insertion order.
- Animation names the code uses:

  | Animation | Needed? | Used for |
  |---|---|---|
  | `idle`, `walk_right`, `walk_left`, `dragging` | Required | Basic movement and dragging |
  | `sneeze` | Optional | Random sneezes |
  | `reaction` | Optional | Click reaction; without it she does a small hop |
  | `surprise`, `eat` | Optional | Leek; without them she skips the surprise and eats without an animation |
- `phrases` is optional; it's the speech-bubble text for that character.
- Character-specific data (phrases, animations, fps, padding) belongs in the pack, not in the user config.
- A pack that's missing sprites currently crashes at load ([Issue #10](https://github.com/CharlesWiiFlowers/MikuPet/issues/10)).

## Platform layer

- **Active window.** `systems/platform/<OS>/get_active_window.py::get_active_window_rect(bus)` returns `(left, top, right, bottom, handle, pid)`. `handle == 0` means there is no active window, and that frame is ignored. On Linux, `pid == 0` means the desktop. MikuPet's own PID is never followed.
- **Transparency.**
  - Windows uses `-transparentcolor #96C8FA`.
  - X11 has no transparent color, so `Linux/window_shape.WindowShape` cuts the window to the sprite's opaque pixels with XShape. It shapes Tk's wrapper window (the XQueryTree parent of `winfo_id()`, which only exists once the window is mapped) and caches masks per frame. Call `.destroy()` to free them.
- **Focus.** Override-redirect windows never get real focus from Tk's `focus_force` on X11. Use `systems/platform/focus.force_focus(widget)`.
- `monitor_bounds.work_area()` uses Win32; on other platforms it falls back to the whole screen. With several monitors on Linux this can be wrong ([Issue #13](https://github.com/CharlesWiiFlowers/MikuPet/issues/13)).
- **Logs and crashes.**
  - `Logger` writes every event except per-frame engine/render events to `data/events.log`; with `debug` on, it also writes the event data to `data/detailed_events.log`.
  - `crash_report.guard()` wraps startup and the main loop, and `install_tk_handler()` catches Tk callback errors. Both write `data/crash.log` and show a message box (the exe has no console).

## Tests

- `tests/helpers.py::TempRootTestCase` patches `FileSystem.root()` to a temporary dir with `assets/` symlinked. It gives you `self.bus`, `self.events`, `self.write_config()` and `self.emitted(event_type)`.
- Write the config file **before** constructing `Config`, then call `config.load()` to start the World. See `tests/test_world.py` and `tests/test_leek.py`.
- Drive frames manually: emit `ENGINE_PRE_UPDATE`, `ENGINE_UPDATE` and `ENGINE_RENDER` on the world bus, and `WINDOW_STATE_UPDATED` with a fake window dict.
- Tk tests skip themselves when there is no display. Linux/X11 parts are tested with fakes (`FakeXlib` in `test_linux_support.py`).
- Native Windows and native Wayland are not covered by any test. Say so when you change those code paths.

## Contribution conventions

- **Branches:** `main` is releases and `OnWork` is integration. Branch from `OnWork` as `feat/...` or `fix/...`, and open PRs against `OnWork`. Each requested feature or fix gets its own PR.
- **CHANGELOG:** every PR adds an entry to `CHANGELOG.md` under the upcoming version (`Added`, `Changed`, `Fixed`). Releases are named, e.g. `v1.3.0 World Update`.
- **README:** user-facing changes (features, settings, pack format) are documented there.
- **Code:**
  - Keep the event-driven design: add events instead of direct calls between unrelated modules.
  - One class per behavior, subscribed in `__init__`.
  - No new dependencies without a strong reason.
  - Keep comments short.

## Known issues and TODOs

- [Issue #10](https://github.com/CharlesWiiFlowers/MikuPet/issues/10): a broken or incomplete character pack crashes at startup (it should be validated, falling back to `miku`).
- [Issue #13](https://github.com/CharlesWiiFlowers/MikuPet/issues/13): on Linux with several monitors and no active window, characters can fall below a shorter monitor.
- [Issue #14](https://github.com/CharlesWiiFlowers/MikuPet/issues/14) (good first issue): `Gravity` uses a fixed 100 px sprite height for the ground.
- `AutoWalk` uses a hard-coded 8 px right-side allowance (there's a TODO about making it configurable).
- `systems/monitor_system.py`, `systems/monitor_info.py` and `voice/` are unused.
