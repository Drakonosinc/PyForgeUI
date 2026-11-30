import pygame
from ..Behavior.Element_behavior import ElementBehavior
from ..VisualFX import RetroVisualFX
from .._utils import compute_dt, invoke_callback, normalize_color, step_toward, validate_config_keys

_SCROLL_KEYS = frozenset({
    "type_of_orientation",
    "hover_color",
    "color",
    "color_bar",
    "modern_style",
    "wheel_step",
    "scroll_area",
    "thumb_height",
    "thumb_width",
    "thumb_ratio",
    "width",
    "height",
    "on_change",
})


class ScrollBar(ElementBehavior):
    def __init__(self, config: dict):
        validate_config_keys("ScrollBar", config, _SCROLL_KEYS)
        super().__init__(config)
        self.focusable = config.get("focusable", False)
        self.type_of_orientation = config.get("type_of_orientation", "vertical").lower()
        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            rect = pygame.Rect(*self.position[:4])
        else:
            default_w, default_h = (18, 160) if self.type_of_orientation == "vertical" else (160, 18)
            rect = pygame.Rect(
                int(self.position[0]),
                int(self.position[1]),
                int(config.get("width", default_w)),
                int(config.get("height", default_h)),
            )

        self.hover_color = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.color = normalize_color(config.get("color", (200, 200, 200)))
        self.color_thumb = normalize_color(config.get("color_bar", (56, 189, 248)))
        self.modern_style: bool = config.get("modern_style", True)
        self.wheel_step = config.get("wheel_step", 18)
        self.on_change = config.get("on_change", None)
        raw_area = config.get("scroll_area", None)
        if isinstance(raw_area, pygame.Rect):
            self.scroll_area: pygame.Rect | None = raw_area.copy()
        elif raw_area is not None:
            self.scroll_area = pygame.Rect(raw_area)
        else:
            self.scroll_area = None

        if self.type_of_orientation == "vertical":
            self.thumb_size = min(rect.height, config.get("thumb_height", max(24, int(rect.height * config.get("thumb_ratio", 0.2)))))
            self.thumb_rect = pygame.Rect(rect.x, rect.y, rect.width, self.thumb_size)
            self.content_size = rect.height
        else:
            self.thumb_size = min(rect.width, config.get("thumb_width", max(24, int(rect.width * config.get("thumb_ratio", 0.2)))))
            self.thumb_rect = pygame.Rect(rect.x, rect.y, self.thumb_size, rect.height)
            self.content_size = rect.width
        self.elements = None
        self.initial_positions: list[tuple[float, float]] = []
        self._base_positions: dict[int, tuple[float, float]] = {}
        self._current_offset: int = 0
        self.dragging = False
        self.drag_offset = 0
        self._hover_anim: float = 0.0
        self._anim_last_tick: int | None = None
        self.rect = {"rect": rect, "thumb": self.thumb_rect}

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        if isinstance(self.scroll_area, pygame.Rect):
            self.scroll_area.move_ip(dx, dy)
        if self.initial_positions:
            self.initial_positions = [(x + dx, y + dy) for (x, y) in self.initial_positions]
        if self._base_positions:
            self._base_positions = {k: (x + dx, y + dy) for k, (x, y) in self._base_positions.items()}
        if self.elements:
            vp = self.get_viewport_rect()
            for el in self.elements:
                if getattr(el, "_owner_popup", None) is None:
                    el._scroll_viewport = vp

    def _get_wheel_hit_rect(self) -> pygame.Rect:
        hit = self.rect["rect"].copy()
        if isinstance(self.scroll_area, pygame.Rect):
            hit.union_ip(self.scroll_area)
        elif self.elements and self.initial_positions:
            min_x = min(x for x, _ in self.initial_positions)
            min_y = min(y for _, y in self.initial_positions)
            content_rect = pygame.Rect(min_x, min_y, max(hit.right - min_x, 100), max(hit.height, 40))
            hit.union_ip(content_rect)
        return hit

    def _step_thumb(self, delta_pixels: int) -> None:
        if self.type_of_orientation == "vertical":
            new_pos = self.thumb_rect.y + delta_pixels
            new_pos = max(self.rect["rect"].top, min(new_pos, self.rect["rect"].bottom - self.thumb_size))
            self.thumb_rect.y = new_pos
        else:
            new_pos = self.thumb_rect.x + delta_pixels
            new_pos = max(self.rect["rect"].left, min(new_pos, self.rect["rect"].right - self.thumb_size))
            self.thumb_rect.x = new_pos
        self.scroll_elements()

    def get_value(self) -> float:
        if self.type_of_orientation == "vertical":
            denom = self.rect["rect"].height - self.thumb_size
            return (self.thumb_rect.y - self.rect["rect"].y) / denom if denom > 0 else 0.0
        denom = self.rect["rect"].width - self.thumb_size
        return (self.thumb_rect.x - self.rect["rect"].x) / denom if denom > 0 else 0.0

    def set_value(self, proportion: float, trigger_callback: bool = True) -> None:
        p = max(0.0, min(1.0, float(proportion)))
        if self.type_of_orientation == "vertical":
            denom = max(0, self.rect["rect"].height - self.thumb_size)
            self.thumb_rect.y = self.rect["rect"].y + int(round(p * denom))
        else:
            denom = max(0, self.rect["rect"].width - self.thumb_size)
            self.thumb_rect.x = self.rect["rect"].x + int(round(p * denom))
        self.scroll_elements(trigger_callback=trigger_callback)

    def events(self, event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            self.dragging = False
            return False

        pos = self.get_event_pos(event)
        if event.type == pygame.MOUSEWHEEL:
            if self._is_point_allowed(pos, self._get_wheel_hit_rect()) and self._get_wheel_hit_rect().collidepoint(pos):
                direction = -event.y if event.y != 0 else event.x
                if direction != 0:
                    self._step_thumb(int(direction * self.wheel_step))
                    return True
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (4, 5):
                if self._is_point_allowed(pos, self._get_wheel_hit_rect()) and self._get_wheel_hit_rect().collidepoint(pos):
                    direction = -1 if event.button == 4 else 1
                    self._step_thumb(direction * self.wheel_step)
                    return True
            elif event.button == 1:
                if self._is_point_allowed(pos, self.rect["rect"]):
                    if self.thumb_rect.collidepoint(pos):
                        self.dragging = True
                        self.drag_offset = (
                            (pos[1] - self.thumb_rect.y)
                            if self.type_of_orientation == "vertical"
                            else (pos[0] - self.thumb_rect.x)
                        )
                        return True
                    if self.rect["rect"].collidepoint(pos):
                        if self.type_of_orientation == "vertical":
                            target = pos[1] - self.thumb_size // 2
                            self.thumb_rect.y = max(self.rect["rect"].top, min(target, self.rect["rect"].bottom - self.thumb_size))
                        else:
                            target = pos[0] - self.thumb_size // 2
                            self.thumb_rect.x = max(self.rect["rect"].left, min(target, self.rect["rect"].right - self.thumb_size))
                        self.scroll_elements()
                        return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = False
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            buttons = getattr(event, "buttons", None)
            if buttons is not None and not buttons[0]:
                self.dragging = False
                return False
            if self.type_of_orientation == "vertical":
                new_pos = pos[1] - self.drag_offset
                new_pos = max(self.rect["rect"].top, min(new_pos, self.rect["rect"].bottom - self.thumb_size))
                self.thumb_rect.y = new_pos
            else:
                new_pos = pos[0] - self.drag_offset
                new_pos = max(self.rect["rect"].left, min(new_pos, self.rect["rect"].right - self.thumb_size))
                self.thumb_rect.x = new_pos
            self.scroll_elements()
            return True
        return False

    def scroll_elements(self, trigger_callback: bool = True):
        if not self.elements:
            return
        max_scroll = self.content_size
        proportion = 0.0 if max_scroll <= 0 else self.get_value()
        offset = int(proportion * max_scroll)
        for el, (x0, y0) in zip(self.elements, self.initial_positions):
            if self.type_of_orientation == "vertical":
                target_x, target_y = x0, y0 - offset
            else:
                target_x, target_y = x0 - offset, y0

            dx = int(round(target_x - el.position[0]))
            dy = int(round(target_y - el.position[1]))
            if dx != 0 or dy != 0:
                if hasattr(el, "move"):
                    el.move(dx, dy)
                else:
                    el.position = (target_x, target_y)

            if hasattr(el, "scroll") and isinstance(el.scroll, ScrollBar) and el.scroll.elements:
                el.scroll.initial_positions = [(sub_el.position[0], sub_el.position[1]) for sub_el in el.scroll.elements]

        self._current_offset = offset
        if trigger_callback:
            if callable(self.on_change):
                invoke_callback(self.on_change, proportion)
            self.execute_commands(proportion)

    def get_viewport_rect(self) -> pygame.Rect | None:
        if not self.screen:
            return None
        if isinstance(self.scroll_area, pygame.Rect):
            return self.scroll_area.copy()
        if not self.initial_positions:
            return None
        scr_w, scr_h = self.screen.get_size()
        if self.type_of_orientation == "vertical":
            top = int(min(y for _, y in self.initial_positions)) - 2
            return pygame.Rect(0, top, scr_w, max(1, scr_h - top))
        left = int(min(x for x, _ in self.initial_positions)) - 2
        return pygame.Rect(left, 0, max(1, scr_w - left), scr_h)

    def _draw_body(self) -> None:
        track = self.rect["rect"]
        thumb = self.thumb_rect
        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()

        if self.modern_style:
            is_hovered = self.dragging or (
                eff_enabled
                and not suppress_hover
                and self.detect_mouse
                and not self._is_occluded_by_popup(thumb, mouse_pos)
                and thumb.collidepoint(mouse_pos)
            )
            target = 1.0 if is_hovered else 0.0
            dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
            self._hover_anim = step_toward(self._hover_anim, target, 0.3, dt)

            rad = max(4, min(track.width, track.height) // 2)
            track_surf = pygame.Surface((track.width, track.height), pygame.SRCALPHA)
            pygame.draw.rect(track_surf, (10, 16, 32, 210), track_surf.get_rect(), border_radius=rad)
            pygame.draw.rect(track_surf, (45, 78, 125, 165), track_surf.get_rect(), 1, border_radius=rad)
            self.screen.blit(track_surf, track.topleft)

            base_c = self.color_thumb
            hov_c = self.hover_color
            thumb_c = RetroVisualFX.lerp_color(base_c, hov_c, self._hover_anim)

            pad = 4
            t_surf = pygame.Surface((thumb.width + pad * 2, thumb.height + pad * 2), pygame.SRCALPHA)
            local_t = pygame.Rect(pad, pad, thumb.width, thumb.height)
            if self._hover_anim > 0.02:
                pygame.draw.rect(t_surf, (*thumb_c, int(85 * self._hover_anim)), local_t.inflate(4, 4), border_radius=rad + 2)
            pygame.draw.rect(t_surf, (*thumb_c, 235), local_t.inflate(-2, -2), border_radius=rad)
            pygame.draw.rect(t_surf, (*RetroVisualFX.brighten(thumb_c, 45), 255), local_t.inflate(-2, -2), 1, border_radius=rad)

            cx, cy = local_t.centerx, local_t.centery
            if self.type_of_orientation == "vertical" and thumb.height >= 16:
                for dy in (-3, 0, 3):
                    pygame.draw.line(t_surf, (10, 16, 32, 190), (cx - 4, cy + dy), (cx + 4, cy + dy), 1)
            elif self.type_of_orientation != "vertical" and thumb.width >= 16:
                for dx in (-3, 0, 3):
                    pygame.draw.line(t_surf, (10, 16, 32, 190), (cx + dx, cy - 4), (cx + dx, cy + 4), 1)

            self.screen.blit(t_surf, (thumb.x - pad, thumb.y - pad))
        else:
            pygame.draw.rect(self.screen, self.color, track)
            pygame.draw.rect(self.screen, self.color_thumb, thumb)

        if self.detect_mouse:
            self.mouse_collision(thumb, mouse_pos)
        if self.pressed and not self._managed_by_events:
            self._draw_fallback_poll(thumb, mouse_pos)

    def draw(self):
        if not getattr(self, "visible", True) or self._is_visual_occluded_by_popup(self.rect["rect"]):
            self.states["is_hovered"] = False
            return
        vp = self._get_clip_rect()
        if isinstance(vp, pygame.Rect):
            if not vp.colliderect(self.rect["rect"]):
                self.states["is_hovered"] = False
                return
            prev_clip = self.screen.get_clip()
            eff = prev_clip.clip(vp) if (prev_clip and prev_clip.width > 0 and prev_clip.height > 0) else vp
            self.screen.set_clip(eff)
            try:
                self._draw_body()
            finally:
                self.screen.set_clip(prev_clip)
            return
        self._draw_body()

    def draw_hover_effect(self):
        if self.modern_style:
            return self.thumb_rect
        return pygame.draw.rect(self.screen, self.hover_color, self.thumb_rect)

    def update_elements(self, elements: list):
        new_elements = list(elements)
        if (
            self.elements is not None
            and len(new_elements) == len(self.elements)
            and all(a is b for a, b in zip(new_elements, self.elements))
            and len(self.initial_positions) == len(new_elements)
        ):
            vp = self.get_viewport_rect()
            for el in self.elements:
                if getattr(el, "_owner_popup", None) is None:
                    el._scroll_owner = self
                    el._scroll_viewport = vp
            return

        new_initial: list[tuple[float, float]] = []
        new_base: dict[int, tuple[float, float]] = {}
        for el in new_elements:
            eid = id(el)
            if eid in self._base_positions:
                base_pos = self._base_positions[eid]
            else:
                base_pos = (el.position[0], el.position[1])
            new_initial.append(base_pos)
            new_base[eid] = base_pos

        self.elements = new_elements
        self.initial_positions = new_initial
        self._base_positions = new_base

        if self.elements:
            if self.type_of_orientation == "vertical":
                start_pos = min(y for _, y in self.initial_positions)
                end_pos = self._compute_unscrolled_end()
                visible_span = self.scroll_area.height if isinstance(self.scroll_area, pygame.Rect) else self.rect["rect"].height
            else:
                start_pos = min(x for x, _ in self.initial_positions)
                end_pos = self._compute_unscrolled_end()
                visible_span = self.scroll_area.width if isinstance(self.scroll_area, pygame.Rect) else self.rect["rect"].width
            self.content_size = max(0, (end_pos - start_pos) - visible_span + 24)
            vp = self.get_viewport_rect()
            for el in self.elements:
                if getattr(el, "_owner_popup", None) is None:
                    el._scroll_owner = self
                    el._scroll_viewport = vp
            if self._current_offset != 0:
                self.scroll_elements(trigger_callback=False)
        else:
            self.content_size = 0

    def _compute_unscrolled_end(self) -> int:
        max_bound = 0
        if not self.elements:
            return 0
        for el, (x0, y0) in zip(self.elements, self.initial_positions):
            b = el.get_bounding_rect() if hasattr(el, "get_bounding_rect") else getattr(el, "rect", None)
            if isinstance(b, pygame.Rect):
                if self.type_of_orientation == "vertical":
                    max_bound = max(max_bound, int(y0) + b.height)
                else:
                    max_bound = max(max_bound, int(x0) + b.width)
        return max_bound

    def return_rect(self):
        def get_bound(val):
            if isinstance(val, pygame.Rect):
                return val.bottom if self.type_of_orientation == "vertical" else val.right
            if isinstance(val, dict):
                return max((get_bound(v) for v in val.values() if isinstance(v, (pygame.Rect, dict))), default=0)
            if hasattr(val, "rect"):
                return get_bound(val.rect)
            return 0

        max_bound = 0
        if self.elements:
            for el in self.elements:
                rect = getattr(el, "rect", None)
                if isinstance(rect, dict):
                    for v in rect.values():
                        max_bound = max(max_bound, get_bound(v))
                else:
                    max_bound = max(max_bound, get_bound(rect))
        return max_bound
