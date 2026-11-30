import pygame
from ..Behavior.Element_behavior import ElementBehavior
from ..VisualFX import RetroVisualFX
from .._utils import compute_dt, normalize_color, point_in_polygon, step_toward, validate_config_keys

_POLYGON_KEYS = frozenset({
    "hover_position",
    "position2",
    "color",
    "outline_color",
    "color2",
    "hover_color",
    "modern_style",
})


class PolygonButton(ElementBehavior):
    def __init__(self, config: dict):
        validate_config_keys("PolygonButton", config, _POLYGON_KEYS)
        super().__init__(config)
        self.hover_position = config.get("hover_position", config.get("position2", self.position))
        self.color = normalize_color(config.get("color", (255, 255, 255)))
        raw_outline = config.get("outline_color", config.get("color2", None))
        self.outline_color = normalize_color(raw_outline) if raw_outline is not None else None
        self.hover_color = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.modern_style: bool = config.get("modern_style", True)
        self._hover_anim: float = 0.0
        self._anim_last_tick: int | None = None
        self._recompute_rect()

    def _recompute_rect(self) -> None:
        pts = list(self.position) if self.position else []
        if self.hover_position and len(self.hover_position) >= 3:
            pts.extend(self.hover_position)
        if pts:
            min_x = int(min(p[0] for p in pts))
            max_x = int(max(p[0] for p in pts))
            min_y = int(min(p[1] for p in pts))
            max_y = int(max(p[1] for p in pts))
            self.rect = pygame.Rect(min_x, min_y, max(1, max_x - min_x + 1), max(1, max_y - min_y + 1))
        else:
            self.rect = pygame.Rect(0, 0, 0, 0)

    def _get_interpolated_points(self, t: float) -> list[tuple[float, float]]:
        if t <= 0.01 or not self.hover_position or len(self.hover_position) != len(self.position):
            return list(self.position)
        return [
            (
                p1[0] + (p2[0] - p1[0]) * t,
                p1[1] + (p2[1] - p1[1]) * t,
            )
            for p1, p2 in zip(self.position, self.hover_position)
        ]

    def hit_test(self, pos: tuple[int, int]) -> bool:
        if not self.rect.collidepoint(pos):
            return False
        pts = self._get_interpolated_points(self._hover_anim)
        return point_in_polygon(pos, pts)

    def events(self, event: pygame.event.Event) -> bool:
        return self.handle_button_event(event, hit_fn=self.hit_test)

    def _draw_body(self) -> None:
        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()
        is_hovered = (
            eff_enabled
            and not suppress_hover
            and self.detect_mouse
            and not self._is_occluded_by_popup(self.rect, mouse_pos)
            and self.hit_test(mouse_pos)
        )
        target = 1.0 if is_hovered else 0.0
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        self._hover_anim = step_toward(self._hover_anim, target, 0.35, dt)

        if self.modern_style:
            pts = self._get_interpolated_points(self._hover_anim)
            RetroVisualFX.draw_glow_polygon(
                self.screen,
                pts,
                fill_color=self.color,
                outline_color=self.outline_color,
                hover_color=self.hover_color,
                hover_progress=self._hover_anim,
                enabled=bool(eff_enabled and (self.detect_mouse or self.pressed or self.outline_color is not None)),
            )
        else:
            pygame.draw.polygon(self.screen, self.color, self.position)
            if self.outline_color is not None:
                pygame.draw.polygon(self.screen, self.outline_color, self.position, 2)

        if self.detect_mouse:
            if is_hovered:
                self.mouse_collision(self.rect, mouse_pos)
            else:
                self.states["is_hovered"] = False
                self.states["detect_hover"] = True

        if self.pressed:
            if self._managed_by_events:
                self._tick_repeat_hold(mouse_pos, hit_fn=self.hit_test)
                if self.states.get("active", False):
                    self.draw_pressed_effect()
            else:
                self._draw_fallback_poll(self.rect, mouse_pos, hit_fn=self.hit_test)

    def draw(self):
        if not getattr(self, "visible", True) or self._is_visual_occluded_by_popup(self.rect):
            self.states["is_hovered"] = False
            self.states["active"] = False
            return
        vp = self._get_clip_rect()
        if isinstance(vp, pygame.Rect):
            if not vp.colliderect(self.rect):
                self.states["is_hovered"] = False
                self.states["active"] = False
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
            return self.rect
        return pygame.draw.polygon(self.screen, self.hover_color, self.hover_position)

    def change_item(self, config: dict):
        if "color" in config:
            self.color = normalize_color(config["color"])
        if "outline_color" in config or "color2" in config:
            raw = config.get("outline_color", config.get("color2", self.outline_color))
            self.outline_color = normalize_color(raw) if raw is not None else None
        if "hover_color" in config:
            self.hover_color = normalize_color(config["hover_color"])
        self.detect_mouse = config.get("detect_mouse", self.detect_mouse)
        self.pressed = config.get("pressed", self.pressed)
