import pygame
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import get_default_font, normalize_color, validate_config_keys

_PANEL_KEYS = frozenset({
    "font",
    "title",
    "text",
    "draggable",
    "clip_children",
    "opaque",
    "clamp_to_screen",
    "color",
    "color_back",
    "header_color",
    "border_color",
    "hover_color",
    "border",
    "border_radius",
    "header_height",
    "width",
    "height",
    "children",
    "modern_style",
})


class Panel(ElementBehavior):
    """Container widget with optional header bar, dragging, clipping, and child management."""

    def __init__(self, config: dict) -> None:
        if type(self) is Panel:
            validate_config_keys("Panel", config, _PANEL_KEYS)
        super().__init__(config)
        self.focusable = config.get("focusable", False)
        self.font: pygame.font.Font = config.get("font") or get_default_font(24)
        self.title: str = config.get("title", config.get("text", ""))
        self.draggable: bool = config.get("draggable", False)
        self.clip_children: bool = config.get("clip_children", False)
        self.opaque: bool = config.get("opaque", True)
        self.clamp_to_screen: bool = config.get("clamp_to_screen", True)
        self.modern_style: bool = config.get("modern_style", True)
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (32, 36, 44)))
        self.header_color: tuple = normalize_color(config.get("header_color", (48, 54, 66)))
        self.border_color: tuple = normalize_color(config.get("border_color", (110, 120, 140)))
        self.border: int = config.get("border", 2)
        self.border_radius: int = config.get("border_radius", 6)
        self.header_height: int = config.get("header_height", 30 if self.title else 0)

        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            self.rect = pygame.Rect(*self.position[:4])
        else:
            self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), config.get("width", 300), config.get("height", 220))

        self.children: list = list(config.get("children", []))
        self.dragging: bool = False
        self._drag_offset: tuple[int, int] = (0, 0)
        self._update_surfaces()

    def _update_surfaces(self) -> None:
        self._title_surface = self.font.render(str(self.title), True, self.color) if self.title else None
        self.header_rect = pygame.Rect(self.rect.x, self.rect.y, self.rect.width, self.header_height if self.header_height > 0 else 28)

    def get_content_rect(self) -> pygame.Rect:
        """Returns the inner content rectangle excluding border and header bar."""
        return pygame.Rect(
            self.rect.x + self.border,
            self.rect.y + self.header_height + self.border,
            max(0, self.rect.width - self.border * 2),
            max(0, self.rect.height - self.header_height - self.border * 2),
        )

    def add_child(self, child, relative_pos: tuple[int, int] | None = None):
        if relative_pos is not None and hasattr(child, "set_position"):
            y_off = self.header_height if self.title else 0
            child.set_position(self.rect.x + relative_pos[0], self.rect.y + y_off + relative_pos[1])
        if child not in self.children:
            self.children.append(child)
        return child

    def remove_child(self, child) -> None:
        if child in self.children:
            self.children.remove(child)

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        self.header_rect.move_ip(dx, dy)
        for child in list(self.children):
            if hasattr(child, "move"):
                child.move(dx, dy)

    def _clamp_move(self, target_x: int, target_y: int) -> tuple[int, int]:
        if not self.clamp_to_screen:
            return (target_x, target_y)
        scr_w, scr_h = self.screen.get_size()
        if self.rect.width <= scr_w:
            clamped_x = max(0, min(target_x, scr_w - self.rect.width))
        else:
            clamped_x = max(scr_w - self.rect.width, min(target_x, 0))
        hdr_h = max(self.header_height, 28) if self.title else min(self.rect.height, 28)
        if self.rect.height <= scr_h:
            clamped_y = max(0, min(target_y, scr_h - self.rect.height))
        else:
            clamped_y = max(0, min(target_y, max(0, scr_h - hdr_h)))
        return (clamped_x, clamped_y)

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            self.dragging = False
            return False

        pos = self.get_event_pos(event)
        parent_clip = self._get_clip_rect()
        if self.clip_children:
            content = self.get_content_rect()
            child_clip = content.clip(parent_clip) if isinstance(parent_clip, pygame.Rect) else content
        else:
            child_clip = parent_clip

        is_pointer_start = event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL)

        for child in reversed(list(self.children)):
            if not getattr(child, "visible", True) or not hasattr(child, "events"):
                continue
            is_active_drag = bool(getattr(child, "dragging", False)) or bool(getattr(child, "states", {}).get("active", False))
            if self.clip_children and is_pointer_start and not is_active_drag:
                if not child_clip.collidepoint(pos):
                    continue
            prev_clip = getattr(child, "_clip_rect", None)
            prev_scale = getattr(child, "_coord_scale", None)
            prev_managed = getattr(child, "_managed_by_events", False)
            child._clip_rect = child_clip
            child._coord_scale = self._coord_scale
            child._managed_by_events = True
            try:
                if child.events(event):
                    return True
            finally:
                child._clip_rect = prev_clip
                child._coord_scale = prev_scale
                if not prev_managed and not getattr(child, "_managed_by_events", False):
                    child._managed_by_events = prev_managed

        if self.draggable:
            drag_zone = self.header_rect if (self.title and self.header_height > 0) else self.rect
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._is_point_allowed(pos) and drag_zone.collidepoint(pos):
                    self.dragging = True
                    self._drag_offset = (pos[0] - self.rect.x, pos[1] - self.rect.y)
                    return True
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.dragging:
                    self.dragging = False
                    return True
            elif event.type == pygame.MOUSEMOTION and self.dragging:
                buttons = getattr(event, "buttons", None)
                if buttons is not None and not buttons[0]:
                    self.dragging = False
                else:
                    new_x, new_y = self._clamp_move(pos[0] - self._drag_offset[0], pos[1] - self._drag_offset[1])
                    self.move(new_x - self.rect.x, new_y - self.rect.y)
                    return True

        if self.opaque and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
            if self._is_point_allowed(pos) and self.rect.collidepoint(pos):
                return True

        return False

    def draw(self) -> None:
        if not self.visible:
            return
        pygame.draw.rect(self.screen, self.color_back, self.rect, border_radius=self.border_radius)
        if self.title and self.header_height > 0:
            hdr = pygame.Rect(self.rect.x, self.rect.y, self.rect.width, self.header_height)
            pygame.draw.rect(
                self.screen,
                self.header_color,
                hdr,
                border_top_left_radius=self.border_radius,
                border_top_right_radius=self.border_radius,
            )
            if self._title_surface:
                ty = hdr.centery - self._title_surface.get_height() // 2
                self.screen.blit(self._title_surface, (hdr.x + 10, ty))

        if self.border > 0:
            pygame.draw.rect(self.screen, self.border_color, self.rect, self.border, border_radius=self.border_radius)

        prev_clip = self.screen.get_clip()
        parent_clip = self._get_clip_rect()
        if self.clip_children:
            content_rect = self.get_content_rect()
            effective_clip = content_rect.clip(parent_clip) if isinstance(parent_clip, pygame.Rect) else content_rect
            if prev_clip and prev_clip.width > 0 and prev_clip.height > 0:
                self.screen.set_clip(prev_clip.clip(effective_clip))
            else:
                self.screen.set_clip(effective_clip)
        else:
            effective_clip = parent_clip

        parent_disabled = not self._is_effectively_enabled()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))

        try:
            for child in list(self.children):
                if not getattr(child, "visible", True) or not hasattr(child, "draw"):
                    continue
                prev_pd = getattr(child, "_parent_disabled", False)
                prev_sh = getattr(child, "_ui_suppress_hover", False)
                prev_cr = getattr(child, "_clip_rect", None)
                prev_sc = getattr(child, "_coord_scale", None)
                child._parent_disabled = prev_pd or parent_disabled
                child._ui_suppress_hover = prev_sh or suppress_hover
                child._clip_rect = effective_clip
                if self._coord_scale is not None:
                    child._coord_scale = self._coord_scale
                if self._managed_by_events:
                    child._managed_by_events = True
                try:
                    child.draw()
                finally:
                    child._parent_disabled = prev_pd
                    child._ui_suppress_hover = prev_sh
                    child._clip_rect = prev_cr
                    child._coord_scale = prev_sc
        finally:
            if self.clip_children:
                self.screen.set_clip(prev_clip)

    def draw_hover_effect(self) -> None:
        pass
