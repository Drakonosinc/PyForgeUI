import pygame
from .Behavior.Mouse_collision import MouseCollision
from .Containers.Modal import Modal
from .Elements.Tooltip import Tooltip
from ._utils import get_default_font, validate_config_keys

_MANAGER_KEYS = frozenset({
    "screen",
    "window",
    "font",
    "tooltip_delay_ms",
    "navigation",
    "base_resolution",
    "auto_resize",
})


class UIManager:
    """High-level UI orchestrator handling Z-order rendering, modal blocking, focus, navigation, scaling, and tooltips."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("UIManager", config, _MANAGER_KEYS)
        self.screen: pygame.Surface = config["screen"]
        self.window = config.get("window", None)
        self.font: pygame.font.Font = config.get("font") or get_default_font(20)
        self.navigation: bool = config.get("navigation", True)
        self.auto_resize: bool = config.get("auto_resize", True)
        raw_base = config.get("base_resolution", None)
        self.base_resolution: tuple[int, int] | None = (int(raw_base[0]), int(raw_base[1])) if raw_base else None
        self._logical_surface: pygame.Surface | None = (
            pygame.Surface(self.base_resolution, pygame.SRCALPHA) if self.base_resolution else None
        )
        self.widgets: list = []
        self.modals: list = []
        self.shared_tooltip = Tooltip({
            "screen": self._logical_surface if self._logical_surface is not None else self.screen,
            "window": self.window,
            "font": self.font,
            "delay_ms": config.get("tooltip_delay_ms", 350),
        })
        self._hovered_widget = None
        self._hover_start_ticks: int | None = None
        self.focused_widget = None
        self._keyboard_nav_active: bool = False
        self._last_top_blocking_modal = None
        self._last_joy_nav_tick: int = -1000

    def _target_surface(self) -> pygame.Surface:
        return self._logical_surface if self._logical_surface is not None else self.screen

    def _coord_scale_factor(self) -> tuple[float, float] | None:
        if self.base_resolution is None:
            return None
        sw, sh = self.screen.get_size()
        bw, bh = self.base_resolution
        if sw <= 0 or sh <= 0 or (sw == bw and sh == bh):
            return None
        return (bw / sw, bh / sh)

    def _mark_managed(self, obj) -> None:
        if hasattr(obj, "_managed_by_events"):
            obj._managed_by_events = True
        if self._logical_surface is not None and hasattr(obj, "screen"):
            obj.screen = self._logical_surface
        scale = self._coord_scale_factor()
        if hasattr(obj, "_coord_scale"):
            obj._coord_scale = scale
        if hasattr(obj, "children"):
            for ch in obj.children:
                self._mark_managed(ch)
        if hasattr(obj, "tabs"):
            for lst in obj.tabs.values():
                for ch in lst:
                    self._mark_managed(ch)
        if hasattr(obj, "buttons"):
            for ch in obj.buttons:
                self._mark_managed(ch)
        if hasattr(obj, "button_dropdown"):
            self._mark_managed(obj.button_dropdown)
        if hasattr(obj, "option_buttons") and isinstance(obj.option_buttons, dict):
            for ch in obj.option_buttons.values():
                self._mark_managed(ch)
        if hasattr(obj, "scroll"):
            self._mark_managed(obj.scroll)

    def add(self, *widgets):
        for w in widgets:
            if isinstance(w, Modal):
                if w not in self.modals:
                    self.modals.append(w)
            else:
                if w not in self.widgets:
                    self.widgets.append(w)
            self._mark_managed(w)
        return widgets[0] if len(widgets) == 1 else widgets

    def remove(self, widget) -> None:
        if widget in self.widgets:
            self.widgets.remove(widget)
        if widget in self.modals:
            self.modals.remove(widget)
        if self.focused_widget is widget:
            self.focused_widget = None
        if self._hovered_widget is widget:
            self._hovered_widget = None
            self._hover_start_ticks = None

    def clear(self) -> None:
        self.widgets.clear()
        self.modals.clear()
        self.focused_widget = None
        self._hovered_widget = None
        self._hover_start_ticks = None

    def _iter_all_nodes(self, roots):
        for item in roots:
            yield item
            if hasattr(item, "tabs") and isinstance(item.tabs, dict):
                for tab_list in item.tabs.values():
                    yield from self._iter_all_nodes(tab_list)
            if hasattr(item, "children"):
                yield from self._iter_all_nodes(item.children)
            if hasattr(item, "buttons"):
                yield from self._iter_all_nodes(item.buttons)

    def values(self) -> dict:
        """Returns a dictionary mapping every widget `id` to its current value."""
        out: dict = {}
        for item in self._iter_all_nodes([*self.widgets, *self.modals]):
            wid = getattr(item, "id", None)
            if wid is None:
                continue
            if hasattr(item, "get_value"):
                out[wid] = item.get_value()
            elif hasattr(item, "text"):
                out[wid] = item.text
        return out

    def get_by_id(self, widget_id: str):
        """Finds and returns the first widget matching the given `id`, or None."""
        for item in self._iter_all_nodes([*self.widgets, *self.modals]):
            if getattr(item, "id", None) == widget_id:
                return item
        return None

    def handle_resize(self, width: int, height: int) -> None:
        """Applies configured anchors across all widgets and modals for a new viewport size."""
        new_size = (int(width), int(height))
        for item in [*self.widgets, *self.modals]:
            if hasattr(item, "apply_anchor"):
                item.apply_anchor(new_size)

    def _sorted_visible_modals(self) -> list:
        visible = [(idx, m) for idx, m in enumerate(self.modals) if getattr(m, "visible", False)]
        visible.sort(key=lambda pair: (getattr(pair[1], "_open_order", 0), pair[0]))
        return [m for _, m in visible]

    def _contains_widget(self, root, target) -> bool:
        if root is target:
            return True
        if hasattr(root, "tabs") and getattr(root, "active_tab", None) in root.tabs:
            for ch in root.tabs[root.active_tab]:
                if self._contains_widget(ch, target):
                    return True
        if hasattr(root, "children"):
            for ch in root.children:
                if self._contains_widget(ch, target):
                    return True
        if hasattr(root, "buttons"):
            for ch in root.buttons:
                if self._contains_widget(ch, target):
                    return True
        return False

    def _cancel_active_interactions(self, roots) -> None:
        for item in self._iter_all_nodes(roots):
            if getattr(item, "is_dropdown_open", False) and hasattr(item, "close_dropdown"):
                item.close_dropdown(block_click=False)
            if hasattr(item, "stop_listening"):
                item.stop_listening()
            if hasattr(item, "cancel_interaction"):
                item.cancel_interaction()
            elif hasattr(item, "dragging"):
                item.dragging = False
            if hasattr(item, "states") and isinstance(item.states, dict):
                item.states["active"] = False
                item.states["is_hovered"] = False

    def _sync_modal_transition(self, visible_modals: list) -> None:
        blocking_modals = [m for m in visible_modals if getattr(m, "block_background", True)]
        top_blocking = blocking_modals[-1] if blocking_modals else None
        if top_blocking is not None and top_blocking is not self._last_top_blocking_modal:
            self._cancel_active_interactions(self.widgets)
            for m in visible_modals:
                if m is not top_blocking:
                    self._cancel_active_interactions([m])
            if self.focused_widget is not None and not self._contains_widget(top_blocking, self.focused_widget):
                self.focused_widget = None
        self._last_top_blocking_modal = top_blocking

    def _find_listening_keybind(self, roots):
        for item in self._iter_all_nodes(roots):
            if getattr(item, "listening", False) and getattr(item, "visible", True) and getattr(item, "enabled", True):
                return item
        return None

    def _has_active_text_input(self, roots) -> bool:
        for item in self._iter_all_nodes(roots):
            if hasattr(item, "show_player") and getattr(item, "states", {}).get("active", False):
                if getattr(item, "visible", True) and getattr(item, "enabled", True):
                    return True
        return False

    def _iter_focusable(self, roots):
        for item in roots:
            if not getattr(item, "visible", True) or not getattr(item, "enabled", True):
                continue
            if hasattr(item, "tabs") and getattr(item, "active_tab", None) in item.tabs:
                yield from self._iter_focusable(item.tabs[item.active_tab])
            if hasattr(item, "children"):
                yield from self._iter_focusable(item.children)
            if hasattr(item, "buttons"):
                yield from self._iter_focusable(item.buttons)
            if getattr(item, "focusable", False):
                yield item

    def _move_focus(self, roots, step: int) -> bool:
        candidates = list(self._iter_focusable(roots))
        if not candidates:
            return False
        if self.focused_widget in candidates:
            idx = (candidates.index(self.focused_widget) + step) % len(candidates)
        else:
            idx = 0 if step >= 0 else len(candidates) - 1
        self.focused_widget = candidates[idx]
        self._keyboard_nav_active = True
        return True

    def _handle_nav_event(self, event: pygame.event.Event, scope_roots: list, active_modal=None) -> bool:
        if not self.navigation:
            return False
        if self._has_active_text_input(scope_roots) or self._find_listening_keybind(scope_roots) is not None:
            return False

        candidates = list(self._iter_focusable(scope_roots))
        if self.focused_widget not in candidates:
            self.focused_widget = None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                mods = pygame.key.get_mods() if pygame.key.get_focused() or hasattr(pygame.key, "get_mods") else 0
                step = -1 if (mods & pygame.KMOD_SHIFT) else 1
                return self._move_focus(scope_roots, step)
            if event.key in (pygame.K_DOWN, pygame.K_RIGHT):
                if event.key == pygame.K_RIGHT and self.focused_widget is not None and hasattr(self.focused_widget, "adjust"):
                    self.focused_widget.adjust(1)
                    self._keyboard_nav_active = True
                    return True
                return self._move_focus(scope_roots, 1)
            if event.key in (pygame.K_UP, pygame.K_LEFT):
                if event.key == pygame.K_LEFT and self.focused_widget is not None and hasattr(self.focused_widget, "adjust"):
                    self.focused_widget.adjust(-1)
                    self._keyboard_nav_active = True
                    return True
                return self._move_focus(scope_roots, -1)
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if self.focused_widget is not None and hasattr(self.focused_widget, "activate"):
                    self.focused_widget.activate()
                    return True
            if event.key == pygame.K_ESCAPE:
                if active_modal is not None and hasattr(active_modal, "close"):
                    active_modal.close()
                    return True
                if self.focused_widget is not None:
                    self.focused_widget = None
                    self._keyboard_nav_active = False
                    return True

        elif event.type == pygame.JOYHATMOTION:
            hx, hy = event.value
            if hy < 0 or (hx > 0 and not (self.focused_widget is not None and hasattr(self.focused_widget, "adjust"))):
                return self._move_focus(scope_roots, 1)
            if hy > 0 or (hx < 0 and not (self.focused_widget is not None and hasattr(self.focused_widget, "adjust"))):
                return self._move_focus(scope_roots, -1)
            if hx != 0 and self.focused_widget is not None and hasattr(self.focused_widget, "adjust"):
                self.focused_widget.adjust(1 if hx > 0 else -1)
                self._keyboard_nav_active = True
                return True

        elif event.type == pygame.JOYAXISMOTION and event.axis in (0, 1):
            val = event.value
            if abs(val) > 0.55:
                try:
                    now = pygame.time.get_ticks()
                except pygame.error:
                    now = 0
                if (now - self._last_joy_nav_tick) >= 180:
                    self._last_joy_nav_tick = now
                    if event.axis == 0 and self.focused_widget is not None and hasattr(self.focused_widget, "adjust"):
                        self.focused_widget.adjust(1 if val > 0 else -1)
                        self._keyboard_nav_active = True
                        return True
                    return self._move_focus(scope_roots, 1 if val > 0 else -1)

        elif event.type == pygame.JOYBUTTONDOWN:
            if event.button == 0 and self.focused_widget is not None and hasattr(self.focused_widget, "activate"):
                self.focused_widget.activate()
                return True
            if event.button == 1:
                if active_modal is not None and hasattr(active_modal, "close"):
                    active_modal.close()
                    return True
                if self.focused_widget is not None:
                    self.focused_widget = None
                    self._keyboard_nav_active = False
                    return True

        return False

    def get_pointer_pos(self, event: pygame.event.Event | None = None) -> tuple[int, int]:
        scale = self._coord_scale_factor()
        if self.window is not None:
            if event is not None and hasattr(event, "pos"):
                for m in ("translate_pos", "convert_pos", "to_logical", "map_pos", "screen_to_virtual"):
                    fn = getattr(self.window, m, None)
                    if callable(fn):
                        pos = tuple(fn(event.pos))
                        return (int(pos[0] * scale[0]), int(pos[1] * scale[1])) if scale is not None else pos
            pos = self.window.get_mouse_pos()
            return (int(pos[0] * scale[0]), int(pos[1] * scale[1])) if scale is not None else pos
        pos = event.pos if (event is not None and hasattr(event, "pos")) else pygame.mouse.get_pos()
        return (int(pos[0] * scale[0]), int(pos[1] * scale[1])) if scale is not None else pos

    def events(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.VIDEORESIZE and self.auto_resize:
            self.handle_resize(event.w, event.h)

        if event.type == pygame.MOUSEBUTTONDOWN:
            self._keyboard_nav_active = False

        scale = self._coord_scale_factor()
        for item in self._iter_all_nodes([*self.widgets, *self.modals]):
            if hasattr(item, "_coord_scale"):
                item._coord_scale = scale

        visible_modals = self._sorted_visible_modals()
        self._sync_modal_transition(visible_modals)
        popup = MouseCollision.get_active_popup()

        if visible_modals:
            top_modal = visible_modals[-1]
            if popup is not None and self._contains_widget(top_modal, popup):
                if hasattr(popup, "handle_popup_event") and popup.handle_popup_event(event):
                    return True

            if event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN):
                kb = self._find_listening_keybind([top_modal])
                if kb is not None and kb.events(event):
                    return True

            if top_modal.events(event):
                return True

            if getattr(top_modal, "block_background", True):
                if self._handle_nav_event(event, [top_modal], active_modal=top_modal):
                    return True
                return event.type in (
                    pygame.MOUSEBUTTONDOWN,
                    pygame.MOUSEBUTTONUP,
                    pygame.MOUSEMOTION,
                    pygame.MOUSEWHEEL,
                    pygame.KEYDOWN,
                    pygame.TEXTINPUT,
                )

        if popup is not None and getattr(popup, "screen", None) is self._target_surface():
            if not any(self._contains_widget(m, popup) for m in visible_modals):
                if hasattr(popup, "handle_popup_event") and popup.handle_popup_event(event):
                    return True

        if event.type in (pygame.KEYDOWN, pygame.JOYBUTTONDOWN):
            kb = self._find_listening_keybind(self.widgets)
            if kb is not None and kb.events(event):
                return True

        for widget in reversed(list(self.widgets)):
            if getattr(widget, "visible", True) and getattr(widget, "enabled", True) and hasattr(widget, "events"):
                if hasattr(widget, "reactivate_pressed"):
                    widget.reactivate_pressed(event)
                if widget.events(event):
                    return True

        if self._handle_nav_event(event, self.widgets):
            return True

        return False

    def _iter_visible_candidates(self, container_list, mouse_pos: tuple[int, int]):
        for item in reversed(list(container_list)):
            if not getattr(item, "visible", True):
                continue
            if hasattr(item, "tabs") and getattr(item, "active_tab", None) in item.tabs:
                yield from self._iter_visible_candidates(item.tabs[item.active_tab], mouse_pos)
            if hasattr(item, "children"):
                yield from self._iter_visible_candidates(item.children, mouse_pos)
            yield item
            if getattr(item, "opaque", False):
                bounds = item.get_bounding_rect() if hasattr(item, "get_bounding_rect") else getattr(item, "rect", None)
                if isinstance(bounds, pygame.Rect) and bounds.collidepoint(mouse_pos):
                    return

    def _find_tooltip_target(self, mouse_pos: tuple[int, int]):
        visible_modals = self._sorted_visible_modals()
        popup = MouseCollision.get_active_popup()

        if popup is not None and hasattr(popup, "get_dropdown_overlay_rect"):
            overlay_rect = popup.get_dropdown_overlay_rect()
            if isinstance(overlay_rect, pygame.Rect) and overlay_rect.collidepoint(mouse_pos):
                if hasattr(popup, "_visible_buttons"):
                    for btn in reversed(popup._visible_buttons()):
                        if getattr(btn, "tooltip_text", None) and getattr(btn, "visible", True):
                            b = btn.get_bounding_rect()
                            if b.collidepoint(mouse_pos):
                                return btn
                return popup if getattr(popup, "tooltip_text", None) else None

        if visible_modals:
            top_modal = visible_modals[-1]
            for item in self._iter_visible_candidates(getattr(top_modal, "children", []), mouse_pos):
                if getattr(item, "tooltip_text", None):
                    bounds = item.get_bounding_rect() if hasattr(item, "get_bounding_rect") else getattr(item, "rect", None)
                    if isinstance(bounds, pygame.Rect) and bounds.collidepoint(mouse_pos):
                        if not hasattr(item, "_get_clip_rect") or not isinstance(item._get_clip_rect(), pygame.Rect) or item._get_clip_rect().collidepoint(mouse_pos):
                            return item
            if getattr(top_modal, "block_background", True):
                return None

        for item in self._iter_visible_candidates(self.widgets, mouse_pos):
            if getattr(item, "tooltip_text", None):
                bounds = item.get_bounding_rect() if hasattr(item, "get_bounding_rect") else getattr(item, "rect", None)
                if isinstance(bounds, pygame.Rect) and bounds.collidepoint(mouse_pos):
                    if hasattr(item, "_get_clip_rect"):
                        vp = item._get_clip_rect()
                        if isinstance(vp, pygame.Rect) and not vp.collidepoint(mouse_pos):
                            continue
                    return item
        return None

    def draw(self) -> None:
        target_surf = self._target_surface()
        if self._logical_surface is not None:
            self._logical_surface.fill((0, 0, 0, 0))

        mouse_pos = self.get_pointer_pos()
        visible_modals = self._sorted_visible_modals()
        self._sync_modal_transition(visible_modals)
        popup = MouseCollision.get_active_popup()

        # Determine top-down hover occlusion so covered controls do not show hover glow
        suppressed_items: list[tuple[object, bool]] = []
        blocking_above = False

        for modal in reversed(visible_modals):
            if blocking_above:
                suppressed_items.append((modal, getattr(modal, "_ui_suppress_hover", False)))
                modal._ui_suppress_hover = True
            if getattr(modal, "block_background", True):
                blocking_above = True

        popup_overlay_rect = None
        if popup is not None and hasattr(popup, "get_dropdown_overlay_rect"):
            r = popup.get_dropdown_overlay_rect()
            if isinstance(r, pygame.Rect) and r.collidepoint(mouse_pos):
                popup_overlay_rect = r

        for widget in reversed(list(self.widgets)):
            if not getattr(widget, "visible", True):
                continue
            occluded = blocking_above
            if not occluded and popup_overlay_rect is not None and widget is not popup:
                if not self._contains_widget(widget, popup):
                    occluded = True
            if occluded:
                suppressed_items.append((widget, getattr(widget, "_ui_suppress_hover", False)))
                widget._ui_suppress_hover = True
            if not occluded and getattr(widget, "opaque", False):
                b = widget.get_bounding_rect() if hasattr(widget, "get_bounding_rect") else getattr(widget, "rect", None)
                if isinstance(b, pygame.Rect) and b.collidepoint(mouse_pos):
                    blocking_above = True

        prev_deferred = MouseCollision._deferred_popup_overlay
        MouseCollision._deferred_popup_overlay = True
        try:
            for widget in list(self.widgets):
                if getattr(widget, "visible", True) and hasattr(widget, "draw"):
                    widget.draw()

            if popup is not None and getattr(popup, "screen", None) is target_surf:
                if not any(self._contains_widget(m, popup) for m in visible_modals):
                    prev_clip = target_surf.get_clip()
                    target_surf.set_clip(None)
                    try:
                        if hasattr(popup, "draw_dropdown_overlay"):
                            popup.draw_dropdown_overlay()
                    finally:
                        target_surf.set_clip(prev_clip)

            for modal in visible_modals:
                if hasattr(modal, "draw"):
                    modal.draw()
                if popup is not None and self._contains_widget(modal, popup):
                    prev_clip = target_surf.get_clip()
                    target_surf.set_clip(None)
                    try:
                        if hasattr(popup, "draw_dropdown_overlay"):
                            popup.draw_dropdown_overlay()
                    finally:
                        target_surf.set_clip(prev_clip)
        finally:
            MouseCollision._deferred_popup_overlay = prev_deferred
            for obj, prev_val in suppressed_items:
                obj._ui_suppress_hover = prev_val

        if self._keyboard_nav_active and self.focused_widget is not None:
            if getattr(self.focused_widget, "visible", True) and getattr(self.focused_widget, "enabled", True):
                fb = self.focused_widget.get_bounding_rect()
                if isinstance(fb, pygame.Rect) and fb.width > 0 and fb.height > 0:
                    pygame.draw.rect(target_surf, (56, 189, 248), fb.inflate(6, 6), 2, border_radius=5)

        target = self._find_tooltip_target(mouse_pos)
        if target is not None:
            now = pygame.time.get_ticks()
            if self._hovered_widget is not target:
                self._hovered_widget = target
                self._hover_start_ticks = now
            elif self._hover_start_ticks is not None and (now - self._hover_start_ticks) >= self.shared_tooltip.delay_ms:
                self.shared_tooltip.draw_at(mouse_pos, target.tooltip_text)
        else:
            self._hovered_widget = None
            self._hover_start_ticks = None

        if self._logical_surface is not None:
            if self.screen.get_size() == self.base_resolution:
                self.screen.blit(self._logical_surface, (0, 0))
            else:
                scaled = pygame.transform.smoothscale(self._logical_surface, self.screen.get_size())
                self.screen.blit(scaled, (0, 0))
