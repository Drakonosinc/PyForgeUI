import pygame
from ..Behavior.Mouse_collision import MouseCollision
from .._utils import compute_dt, get_default_font, normalize_color, step_toward, validate_config_keys

_PROGRESS_KEYS = frozenset({
    "font",
    "min_value",
    "max_value",
    "value",
    "smooth_speed",
    "color",
    "color_back",
    "fill_color",
    "border_color",
    "border",
    "border_radius",
    "show_text",
    "show_percentage",
    "label",
    "text",
    "width",
    "height",
})


class ProgressBar(MouseCollision):
    """HUD / Loading progress bar with smooth interpolation and optional text overlay."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("ProgressBar", config, _PROGRESS_KEYS)
        super().__init__(config)
        self.font: pygame.font.Font = config.get("font") or get_default_font(20)
        self.min_value: float = float(config.get("min_value", 0.0))
        self.max_value: float = float(config.get("max_value", 100.0))
        if self.max_value < self.min_value:
            self.max_value = self.min_value
        raw_val = float(config.get("value", self.max_value))
        self.value: float = max(self.min_value, min(self.max_value, raw_val))
        self._display_value: float = self.value
        self.smooth_speed: float = float(config.get("smooth_speed", 0.2))
        self._anim_last_tick: int | None = None
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (40, 44, 52)))
        self.fill_color: tuple = normalize_color(config.get("fill_color", (75, 200, 110)))
        self.border_color: tuple = normalize_color(config.get("border_color", (180, 185, 195)))
        self.border: int = config.get("border", 2)
        self.border_radius: int = config.get("border_radius", 5)
        self.show_text: bool = config.get("show_text", True)
        self.show_percentage: bool = config.get("show_percentage", False)
        self.label: str = str(config.get("label", config.get("text", "")))
        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            self.rect = pygame.Rect(*self.position[:4])
        else:
            self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), config.get("width", 200), config.get("height", 24))
        self._update_surfaces()

    def _format_text(self) -> str:
        if not self.show_text:
            return ""
        span = max(1e-6, self.max_value - self.min_value)
        pct = int(round(((self.value - self.min_value) / span) * 100))
        if self.show_percentage:
            val_part = f"{pct}%"
        else:
            val_part = f"{int(round(self.value))}/{int(round(self.max_value))}"
        return f"{self.label}: {val_part}" if self.label else val_part

    def _update_surfaces(self) -> None:
        txt = self._format_text()
        self._text_surface = self.font.render(txt, True, self.color) if txt else None

    def set_value(self, value: float) -> None:
        clamped = max(self.min_value, min(self.max_value, float(value)))
        if abs(clamped - self.value) > 1e-6:
            self.value = clamped
            self._update_surfaces()

    def get_value(self) -> float:
        return self.value

    def events(self, event: pygame.event.Event) -> bool:
        return False

    def _draw_body(self) -> None:
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        self._display_value = step_toward(self._display_value, self.value, self.smooth_speed, dt, snap_eps=0.05)

        pygame.draw.rect(self.screen, self.color_back, self.rect, border_radius=self.border_radius)

        span = self.max_value - self.min_value
        ratio = max(0.0, min(1.0, (self._display_value - self.min_value) / span)) if span > 0 else 0.0
        fill_w = int(self.rect.width * ratio)
        if fill_w > 0:
            fill_rect = pygame.Rect(self.rect.x, self.rect.y, fill_w, self.rect.height)
            pygame.draw.rect(self.screen, self.fill_color, fill_rect, border_radius=self.border_radius)

        if self.border > 0:
            pygame.draw.rect(self.screen, self.border_color, self.rect, self.border, border_radius=self.border_radius)

        if self._text_surface:
            tx = self.rect.centerx - self._text_surface.get_width() // 2
            ty = self.rect.centery - self._text_surface.get_height() // 2
            self.screen.blit(self._text_surface, (tx, ty))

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

    def change_item(self, config: dict) -> None:
        if "min_value" in config:
            self.min_value = float(config["min_value"])
        if "max_value" in config:
            self.max_value = max(self.min_value, float(config["max_value"]))
        if "value" in config:
            self.value = max(self.min_value, min(self.max_value, float(config["value"])))
        else:
            self.value = max(self.min_value, min(self.max_value, self.value))
        self._display_value = max(self.min_value, min(self.max_value, self._display_value))
        if "fill_color" in config:
            self.fill_color = normalize_color(config["fill_color"])
        if "label" in config or "text" in config:
            self.label = str(config.get("label", config.get("text", self.label)))
        self._update_surfaces()
