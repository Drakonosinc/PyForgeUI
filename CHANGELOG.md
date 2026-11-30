# Changelog

All notable changes to **PyForgeUI** are documented in this file.

## [1.2.0] - 2026-11-30

### Breaking / Behavioral Updates
- **Switched dependency from `pygame` to `pygame-ce>=2.4.0`**: Eliminates package conflicts with `pygame-ce` and provides prebuilt wheels on Python 3.13 and 3.14. If upgrading from an environment with `pygame` installed, run `pip uninstall pygame` before installing `pyforgeui`.
- **`Text` default `detect_mouse=False`**: Static `Text` labels no longer highlight on hover by default (`TextButton` and interactive controls still default to `detect_mouse=True`). Pass `"detect_mouse": True` explicitly if you want a hoverable `Text` label.

### Fixed
- **Unified Event-Driven Input Pipeline (`UIManager` + Widgets)**:
  - Fixed `Modal` double-firing button clicks, failing to forward events to `CheckBox`/`Slider`, and executing disabled/invisible children.
  - Fixed background click/hover/tooltip leakage behind open `Modal` dialogs, opaque `Panel` / `TabContainer` containers, and open `ComboBox` dropdowns.
  - Fixed `ComboBox` dropdown Z-order so open dropdowns always render on top of widgets added later, and selecting an option blocks click-through cleanly.
  - Fixed `Panel(enabled=False)` and `Panel(clip_children=True)` leaking clicks to disabled or clipped children; added screen clamping for draggable panels.
  - Fixed scaled `window` coordinate translation (`get_event_pos`) across all widgets and containers.
  - Fixed press-outside-then-release-inside and same-frame press+release button bugs; fixed `PolygonButton` to hit-test the actual polygon instead of its bounding box.
  - Fixed `ElementBehavior` timer collision (`pygame.event.custom_type()` instead of `USEREVENT + 1`) and modal-open cancellation of active drags.
  - Fixed `KeybindButton` mutual exclusion (only one button listens at a time).
  - Fixed multiple `Modal` Z-ordering (`_open_order`) and `Modal` subclass recognition (`isinstance(w, Modal)`).
- **Scroll & Layout Fixes**:
  - `ScrollBar` now copies `scroll_area` (preventing double-movement when passing `panel.rect`), moves composite widgets cleanly via `el.move()`, fires `command1` / `on_change`, clips and blocks out-of-viewport widgets, moves with draggable panels, and preserves unscrolled origins when adding elements while scrolled.
  - `StackLayout` and `GridLayout` account for `Slider` labels, auto-reflow on child visibility changes, and remove the forced 64x32 minimum cell size in `GridLayout`.
  - `TabContainer` clamps tab header widths within container bounds, adds `remove_tab()`, and deactivates hidden tab state.
  - `Modal` auto-expands and word-wraps long messages and spaces long button labels without overlap.
- **Controls & Robustness**:
  - `InputText`: added `on_change`, `on_submit`, `command1` on Enter, `max_length`, cursor navigation, horizontal scroll, control-character filtering, and `TEXTINPUT` IME/dead-key support.
  - `ComboBox`: clamped dropdown size to requested height & screen bounds, added `clear_elements()`, `get_value()`, `set_value()`, `on_change`, key-safe option selection, `modern_style` inheritance, and `change_item(position=...)` sync.
  - Fixed `Slider` initial step snapping, `ProgressBar` value clamping, `NumberSpinner` Decimal precision (`0.1 * 3 == 0.3`), `RadioButton` duplicate callback suppression, and text cache invalidation on font bold/italic changes.
  - Fixed callback `invoke_callback()` via `inspect.signature` so internal `TypeError`s propagate without retrying.
  - Fixed `size` tuple/mutation bugs, 2-value `position` support in `InputText`/`ScrollBar`, `modern_style=False` `Text` numeric/4-tuple crashes, and named color parsing (`"green"`, `"black"`).
- **Performance & Packaging**:
  - Shared default font cache (`get_default_font`), zero-allocation `RetroBackdrop` rendering, FPS-independent animation timing (`compute_dt`), split `NeuralFX.py`, removed wildcard imports and broad `except Exception:` blocks, added `py.typed`, `TypedDict` configs, PEP 639 license metadata, and GitHub Actions CI.

### Added
- **Unified Widget API**: `get_value()`, `set_value()`, `on_change`, `id` + `UIManager.values()` / `get_by_id()`, and typo warnings with suggestions for unknown config keys.
- **Themes**: `Theme` presets (`retro_dark`, `flat`, `light`) and dictionary-based themes (`{"*": ..., "TextButton": ...}`) via `ElementsFactory({"theme": ...})` and `set_theme()`.
- **Keyboard & Gamepad Navigation**: Tab/Arrow/Hat/Stick focus movement, Enter/A activation, Esc/B cancel, and `KeybindButton` gamepad binding.
- **Resolution Scaling & Anchors**: `UIManager({"base_resolution": (w, h)})` and widget `"anchor"` support on resize.

## [1.1.0] - 2026-11-29
- Initial public PyPI release with 18 widgets/containers, `RetroVisualFX`, and `RetroBackdrop`.
