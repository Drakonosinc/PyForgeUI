import pygame
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import ellipsize_text, get_default_font, normalize_color, validate_config_keys

_TAB_KEYS = frozenset({
    "font",
    "tab_height",
    "width",
    "height",
    "color",
    "color_back",
    "tab_color",
    "active_tab_color",
    "hover_color",
    "border_color",
    "border",
    "opaque",
    "tabs",
    "modern_style",
})


class TabContainer(ElementBehavior):
    """Tabbed container switching between named pages of child widgets."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("TabContainer", config, _TAB_KEYS)
        super().__init__(config)
        self.focusable = config.get("focusable", False)
        self.font: pygame.font.Font = config.get("font") or get_default_font(24)
        self.tab_height: int = config.get("tab_height", 32)
        self.opaque: bool = config.get("opaque", True)
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (34, 38, 46)))
        self.tab_color: tuple = normalize_color(config.get("tab_color", (50, 56, 68)))
        self.active_tab_color: tuple = normalize_color(config.get("active_tab_color", (75, 135, 215)))
        self.hover_color: tuple = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.border_color: tuple = normalize_color(config.get("border_color", (110, 120, 140)))
        self.border: int = config.get("border", 2)

        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            self.rect = pygame.Rect(*self.position[:4])
        else:
            self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), config.get("width", 400), config.get("height", 260))

        self.tabs: dict[str, list] = {}
        self.tab_rects: dict[str, pygame.Rect] = {}
        self._tab_surfaces: dict[str, pygame.Surface] = {}
        self.active_tab: str | None = None

        for tab_name in config.get("tabs", []):
            self.add_tab(tab_name)

    def _deactivate_tab_widgets(self, tab_name: str | None) -> None:
        if not tab_name or tab_name not in self.tabs:
            return
        for w in list(self.tabs[tab_name]):
            if getattr(w, "is_dropdown_open", False) and hasattr(w, "close_dropdown"):
                w.close_dropdown(block_click=False)
            if hasattr(w, "stop_listening"):
                w.stop_listening()
            if hasattr(w, "cancel_interaction"):
                w.cancel_interaction()
            if hasattr(w, "states") and isinstance(w.states, dict):
                w.states["active"] = False
                w.states["is_hovered"] = False

    def add_tab(self, name: str, children: list | None = None) -> None:
        if name not in self.tabs:
            self.tabs[name] = list(children) if children else []
            if self.active_tab is None:
                self.active_tab = name
            self._rebuild_tab_headers()

    def remove_tab(self, name: str) -> bool:
        """Removes a tab by name and selects an adjacent remaining tab if needed."""
        if name not in self.tabs:
            return False
        self._deactivate_tab_widgets(name)
        names = list(self.tabs.keys())
        idx = names.index(name)
        del self.tabs[name]
        if self.active_tab == name:
            remaining = list(self.tabs.keys())
            if remaining:
                self.active_tab = remaining[min(idx, len(remaining) - 1)]
            else:
                self.active_tab = None
        self._rebuild_tab_headers()
        return True

    def add_to_tab(self, tab_name: str, widget, relative_pos: tuple[int, int] | None = None):
        if tab_name not in self.tabs:
            self.add_tab(tab_name)
        if relative_pos is not None and hasattr(widget, "set_position"):
            widget.set_position(self.rect.x + relative_pos[0], self.rect.y + self.tab_height + relative_pos[1])
        self.tabs[tab_name].append(widget)
        return widget

    def select_tab(self, name: str) -> None:
        if name in self.tabs:
            if self.active_tab != name:
                self._deactivate_tab_widgets(self.active_tab)
            self.active_tab = name
            self.execute_commands(name)

    def _rebuild_tab_headers(self) -> None:
        self.tab_rects.clear()
        self._tab_surfaces.clear()
        names = list(self.tabs.keys())
        if not names:
            return

        gap = 4
        n = len(names)
        natural_widths = [max(60, self.font.size(name)[0] + 24) for name in names]
        total_gaps = gap * max(0, n - 1)
        avail = max(n * 8, self.rect.width - total_gaps)

        if sum(natural_widths) > avail:
            total_nat = max(1, sum(natural_widths))
            widths = [max(8, int(avail * w / total_nat)) for w in natural_widths]
            diff = avail - sum(widths)
            i = 0
            while diff != 0 and n > 0:
                step = 1 if diff > 0 else -1
                if widths[i] + step >= 8:
                    widths[i] += step
                    diff -= step
                i = (i + 1) % n
                if i == 0 and diff < 0 and all(w <= 8 for w in widths):
                    break
        else:
            widths = natural_widths

        x_cursor = self.rect.x
        for name, w in zip(names, widths):
            label = ellipsize_text(self.font, name, max(6, w - 12))
            surf = self.font.render(label, True, self.color)
            self.tab_rects[name] = pygame.Rect(x_cursor, self.rect.y, w, self.tab_height)
            self._tab_surfaces[name] = surf
            x_cursor += w + gap

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        for r in self.tab_rects.values():
            r.move_ip(dx, dy)
        for widget_list in self.tabs.values():
            for w in list(widget_list):
                if hasattr(w, "move"):
                    w.move(dx, dy)

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            return False
        pos = self.get_event_pos(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._is_point_allowed(pos):
                for name, trect in self.tab_rects.items():
                    if trect.collidepoint(pos):
                        if self.sound_touch:
                            self.sound_touch.play(loops=0)
                        self.select_tab(name)
                        return True
        if self.active_tab and self.active_tab in self.tabs:
            clip_rect = self._get_clip_rect()
            for widget in reversed(list(self.tabs[self.active_tab])):
                if not getattr(widget, "visible", True) or not hasattr(widget, "events"):
                    continue
                prev_cr = getattr(widget, "_clip_rect", None)
                prev_sc = getattr(widget, "_coord_scale", None)
                widget._clip_rect = clip_rect
                if self._coord_scale is not None:
                    widget._coord_scale = self._coord_scale
                widget._managed_by_events = True
                try:
                    if widget.events(event):
                        return True
                finally:
                    widget._clip_rect = prev_cr
                    widget._coord_scale = prev_sc

        if self.opaque and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
            if self._is_point_allowed(pos) and self.rect.collidepoint(pos):
                return True
        return False

    def draw(self) -> None:
        if not self.visible:
            return
        body_rect = pygame.Rect(self.rect.x, self.rect.y + self.tab_height, self.rect.width, max(0, self.rect.height - self.tab_height))
        pygame.draw.rect(self.screen, self.color_back, body_rect, border_bottom_left_radius=6, border_bottom_right_radius=6, border_top_right_radius=6)
        pygame.draw.rect(self.screen, self.border_color, body_rect, self.border, border_bottom_left_radius=6, border_bottom_right_radius=6, border_top_right_radius=6)

        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        parent_disabled = not self._is_effectively_enabled()
        clip_rect = self._get_clip_rect()

        for name, trect in self.tab_rects.items():
            bg = self.active_tab_color if name == self.active_tab else self.tab_color
            pygame.draw.rect(self.screen, bg, trect, border_top_left_radius=6, border_top_right_radius=6)
            if not parent_disabled and not suppress_hover and self.detect_mouse and trect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, self.hover_color, trect, 2, border_top_left_radius=6, border_top_right_radius=6)
            else:
                pygame.draw.rect(self.screen, self.border_color, trect, 1, border_top_left_radius=6, border_top_right_radius=6)
            surf = self._tab_surfaces[name]
            self.screen.blit(surf, (trect.centerx - surf.get_width() // 2, trect.centery - surf.get_height() // 2))

        if self.active_tab and self.active_tab in self.tabs:
            for widget in list(self.tabs[self.active_tab]):
                if not getattr(widget, "visible", True) or not hasattr(widget, "draw"):
                    continue
                prev_pd = getattr(widget, "_parent_disabled", False)
                prev_sh = getattr(widget, "_ui_suppress_hover", False)
                prev_cr = getattr(widget, "_clip_rect", None)
                prev_sc = getattr(widget, "_coord_scale", None)
                widget._parent_disabled = prev_pd or parent_disabled
                widget._ui_suppress_hover = prev_sh or suppress_hover
                widget._clip_rect = clip_rect
                if self._coord_scale is not None:
                    widget._coord_scale = self._coord_scale
                if self._managed_by_events:
                    widget._managed_by_events = True
                try:
                    widget.draw()
                finally:
                    widget._parent_disabled = prev_pd
                    widget._ui_suppress_hover = prev_sh
                    widget._clip_rect = prev_cr
                    widget._coord_scale = prev_sc

    def draw_hover_effect(self) -> None:
        pass
