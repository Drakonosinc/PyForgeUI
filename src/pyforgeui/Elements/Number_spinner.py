import pygame
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import (
    get_default_font,
    invoke_callback,
    normalize_color,
    snap_value_to_step,
    step_decimal,
    validate_config_keys,
)

_SPINNER_KEYS = frozenset({
    "font",
    "min_value",
    "max_value",
    "step",
    "value",
    "width",
    "height",
    "color",
    "color_back",
    "button_color",
    "hover_color",
    "border_color",
    "on_change",
})


class NumberSpinner(ElementBehavior):
    """Numeric selector with decrement (-) and increment (+) buttons and display box."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("NumberSpinner", config, _SPINNER_KEYS)
        super().__init__(config)
        self.font: pygame.font.Font = config.get("font") or get_default_font(24)
        self.min_value: float = float(config.get("min_value", 0))
        self.max_value: float = float(config.get("max_value", 99))
        if self.max_value < self.min_value:
            self.max_value = self.min_value
        self.step: float = float(config.get("step", 1))
        raw_val = float(config.get("value", self.min_value))
        self.value: float = snap_value_to_step(raw_val, self.min_value, self.max_value, self.step)
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (45, 48, 56)))
        self.button_color: tuple = normalize_color(config.get("button_color", (65, 72, 86)))
        self.hover_color: tuple = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.border_color: tuple = normalize_color(config.get("border_color", (160, 165, 175)))
        self.on_change = config.get("on_change", None)

        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            x, y, w, h = [int(v) for v in self.position[:4]]
        else:
            x, y = int(self.position[0]), int(self.position[1])
            w, h = config.get("width", 120), config.get("height", 30)

        btn_w = max(24, h)
        self.minus_rect = pygame.Rect(x, y, btn_w, h)
        self.value_rect = pygame.Rect(x + btn_w, y, max(36, w - btn_w * 2), h)
        self.plus_rect = pygame.Rect(self.value_rect.right, y, btn_w, h)
        self.rect = pygame.Rect(x, y, self.plus_rect.right - x, h)
        self._minus_surf = self.font.render("-", True, self.color)
        self._plus_surf = self.font.render("+", True, self.color)
        self._update_surfaces()

    def _format_val(self) -> str:
        if self.step.is_integer() and self.value.is_integer():
            return str(int(self.value))
        return f"{self.value:.2f}"

    def _update_surfaces(self) -> None:
        self._val_surf = self.font.render(self._format_val(), True, self.color)

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        self.minus_rect.move_ip(dx, dy)
        self.value_rect.move_ip(dx, dy)
        self.plus_rect.move_ip(dx, dy)

    def set_value(self, val: float, trigger_callback: bool = True) -> None:
        clamped = snap_value_to_step(float(val), self.min_value, self.max_value, self.step)
        if abs(clamped - self.value) > 1e-9:
            self.value = clamped
            self._update_surfaces()
            if trigger_callback:
                if callable(self.on_change):
                    invoke_callback(self.on_change, self.value)
                self.execute_commands(self.value)

    def get_value(self) -> float:
        return int(self.value) if (self.step.is_integer() and self.value.is_integer()) else self.value

    def increment(self) -> None:
        nxt = step_decimal(self.value, self.step, self.min_value, self.max_value, self.step)
        self.set_value(nxt)

    def decrement(self) -> None:
        nxt = step_decimal(self.value, -self.step, self.min_value, self.max_value, self.step)
        self.set_value(nxt)

    def adjust(self, delta_steps: int) -> None:
        if delta_steps > 0:
            for _ in range(delta_steps):
                self.increment()
        elif delta_steps < 0:
            for _ in range(-delta_steps):
                self.decrement()

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.get_event_pos(event)
            if not self._is_point_allowed(pos, self.rect):
                return False
            if self.minus_rect.collidepoint(pos):
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                self.decrement()
                return True
            if self.plus_rect.collidepoint(pos):
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                self.increment()
                return True
        return False

    def _draw_body(self) -> None:
        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()
        pygame.draw.rect(self.screen, self.button_color, self.minus_rect, border_top_left_radius=4, border_bottom_left_radius=4)
        pygame.draw.rect(self.screen, self.color_back, self.value_rect)
        pygame.draw.rect(self.screen, self.button_color, self.plus_rect, border_top_right_radius=4, border_bottom_right_radius=4)
        pygame.draw.rect(self.screen, self.border_color, self.rect, 2, border_radius=4)

        if eff_enabled and not suppress_hover and self.detect_mouse and not self._is_occluded_by_popup(self.rect, mouse_pos):
            if self.minus_rect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, self.hover_color, self.minus_rect, 2, border_top_left_radius=4, border_bottom_left_radius=4)
            elif self.plus_rect.collidepoint(mouse_pos):
                pygame.draw.rect(self.screen, self.hover_color, self.plus_rect, 2, border_top_right_radius=4, border_bottom_right_radius=4)

        self.screen.blit(self._minus_surf, (self.minus_rect.centerx - self._minus_surf.get_width() // 2, self.minus_rect.centery - self._minus_surf.get_height() // 2))
        self.screen.blit(self._val_surf, (self.value_rect.centerx - self._val_surf.get_width() // 2, self.value_rect.centery - self._val_surf.get_height() // 2))
        self.screen.blit(self._plus_surf, (self.plus_rect.centerx - self._plus_surf.get_width() // 2, self.plus_rect.centery - self._plus_surf.get_height() // 2))

    def draw(self) -> None:
        if not self.visible or self._is_visual_occluded_by_popup(self.rect):
            return
        vp = self._get_clip_rect()
        if isinstance(vp, pygame.Rect):
            if not vp.colliderect(self.rect):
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

    def draw_hover_effect(self) -> None:
        pass
