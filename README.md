# PyForgeUI

[![Ask DeepWiki](https://img.shields.io/badge/Ask-DeepWiki-4B32C3?logo=read-the-docs&logoColor=white)](https://deepwiki.com/Drakonosinc/PyForgeUI)
[![PyPI version](https://img.shields.io/pypi/v/pyforgeui.svg)](https://pypi.org/project/pyforgeui/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**PyForgeUI** is a modular, lightweight, game-ready GUI widget and container library built on top of **`pygame-ce`**. Designed around the `ElementsFactory` and `UIManager` patterns, it lets you build HUDs, RPG inventories, draggable windows, and multi-tab settings screens with cached font surfaces, top-down modal/panel input blocking, keyboard & gamepad navigation, themes, and resolution scaling.

---

## Features

- **18 Built-in Game Widgets & Containers**:
  - **Core Controls**: `Text`, `TextButton`, `PolygonButton`, `InputText`, `Image`, `ImageButton`
  - **Settings & Value Controls**: `CheckBox`, `ToggleSwitch`, `Slider`, `ProgressBar`, `RadioButton` / `RadioGroup`, `NumberSpinner`, `KeybindButton`
  - **Dropdowns & Scrolling**: `ComboBox` (`down`, `up`, `right`, `left`) & `ScrollBar` (`vertical` & `horizontal` with mouse wheel and viewport clipping)
  - **Containers & Layouts**: `Panel` (draggable, screen-clamped, clippable, opaque), `StackLayout`, `GridLayout`, `TabContainer`, `Modal` / `DialogBox`
  - **Feedback**: Automatic floating `Tooltip` with hover delay
- **Single-Path Top-Down Input & Z-Order**: `UIManager` routes pointer and keyboard/gamepad events from top to bottom (active `ComboBox` popups, topmost `Modal`, opaque `Panel`/`TabContainer`, then widgets), blocking background clicks and occluded tooltips.
- **Themes & TypedDict Configs**: Built-in `Theme` presets (`Theme.retro_dark()`, `Theme.flat()`, `Theme.light()`) or plain Python dicts (`{"*": ..., "TextButton": ...}`), plus `TypedDict` definitions in `pyforgeui.types` and typo warnings on unknown config keys.
- **Keyboard, Gamepad & Resolution Scaling**: Optional focus navigation (`Tab`, arrows, D-pad/stick, `Enter`/A, `Esc`/B), `UIManager({"base_resolution": (800, 600)})`, widget `"anchor"` resizing, and `ui.values()` for reading all `id`-tagged controls in one call.
- **High Performance**: Shared default font cache, cached styled text surfaces, FPS-independent animation timing, and pre-baked `RetroBackdrop` layers.

---

## Installation

> **Important:** PyForgeUI depends on **`pygame-ce`** (`>=2.4.0`). If you previously had standard `pygame` installed in the same virtual environment, uninstall it first so the two packages do not overwrite each other's `pygame` module:
> ```bash
> pip uninstall -y pygame
> ```

### From PyPI
```bash
pip install pyforgeui
```

### Local Editable Install (for development or local projects)
```bash
pip install -e .
```

---

## Quickstart

```python
import pygame
from pyforgeui import ElementsFactory

pygame.init()
screen = pygame.display.set_mode((800, 600))
clock = pygame.time.Clock()

factory = ElementsFactory({"screen": screen})
ui = factory.create_UIManager()

panel = factory.create_Panel({
    "position": (200, 120, 400, 320),
    "title": "AUDIO & VIDEO SETTINGS",
    "draggable": True,
})

chk_vsync = factory.create_CheckBox({
    "id": "vsync",
    "position": (230, 175),
    "text": "Enable V-Sync",
    "checked": True,
    "tooltip": "Sync frame rate with monitor refresh rate",
})

sld_volume = factory.create_Slider({
    "id": "volume",
    "position": (230, 245, 260, 14),
    "min_value": 0,
    "max_value": 100,
    "value": 80,
    "label": "Master Volume",
})

btn_apply = factory.create_TextButton({
    "position": (230, 310),
    "text": "Apply Changes",
    "command1": lambda: print("Settings:", ui.values()),
})

for child in (chk_vsync, sld_volume, btn_apply):
    panel.add_child(child)

ui.add(panel)

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        else:
            ui.events(event)

    screen.fill((20, 24, 32))
    ui.draw()
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
```

---

## Widget Reference (Common Keys)

- **All Widgets**: `id`, `position` (2-tuple, 4-tuple, `Rect`, or polygon points), `visible`, `enabled`, `detect_mouse`, `tooltip`, `focusable`, `anchor`, `color`, `hover_color`, `font`, `modern_style`, `command`, `command1..N`, `on_change`
- **Value Controls** (`CheckBox`, `ToggleSwitch`, `Slider`, `NumberSpinner`, `InputText`, `ComboBox`, `KeybindButton`, `RadioButton`): all support `get_value()`, `set_value(val)`, and `on_change`
- **Containers** (`Panel`, `Modal`, `TabContainer`, `StackLayout`, `GridLayout`): `opaque` (default `True` on `Panel`/`Modal`/`TabContainer`), `clip_children`, `draggable`, `clamp_to_screen`, `block_background` (`Modal`)
- **UIManager**: `navigation` (default `True`), `base_resolution` (e.g. `(800, 600)`), `auto_resize` (default `True`), `tooltip_delay_ms`, `values()`, `get_by_id(id)`

---

## Complete Interactive RPG Demo

Run the included multi-screen game UI showcase (`Main Menu`, `Hero Loadout & HUD`, and `System Configuration`):

```bash
python demo_game_ui.py
```

---

## Running Tests & Building the Package

Run the automated test suite:
```bash
python -m unittest discover -s tests -v
```

Build `.whl` and `.tar.gz` distributions for PyPI:
```bash
pip install build twine
python -m build
twine upload dist/*
```
