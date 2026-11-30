import pygame
from ..Behavior.Mouse_collision import MouseCollision
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import normalize_color, validate_config_keys

_IMAGE_KEYS = frozenset({"size", "border_color", "border", "hover_color", "image", "surface"})
_IMAGE_BUTTON_KEYS = _IMAGE_KEYS | frozenset({"pressed_color"})


class Image(MouseCollision):
    """Static or hoverable image/sprite element supporting surfaces, file paths, and scaling."""

    def __init__(self, config: dict) -> None:
        if type(self) is Image:
            validate_config_keys("Image", config, _IMAGE_KEYS)
        super().__init__(config)
        self.size: tuple[int, int] | None = config.get("size", None)
        raw_border_col = config.get("border_color", None)
        self.border_color: tuple | None = normalize_color(raw_border_col) if raw_border_col is not None else None
        self.border: int = config.get("border", 0)
        self.hover_color: tuple = normalize_color(config.get("hover_color", (255, 199, 51)))
        self._raw_surface = self._load_surface(config.get("image", config.get("surface", None)))
        self._update_surfaces()

    def _load_surface(self, source) -> pygame.Surface:
        if isinstance(source, pygame.Surface):
            return source.convert_alpha() if pygame.display.get_init() and pygame.display.get_surface() else source.copy()
        if isinstance(source, str) and source:
            loaded = pygame.image.load(source)
            return loaded.convert_alpha() if pygame.display.get_init() and pygame.display.get_surface() else loaded
        w, h = self.size if self.size else (48, 48)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((70, 80, 100, 255))
        pygame.draw.rect(surf, (140, 160, 190), surf.get_rect(), 2)
        pygame.draw.line(surf, (140, 160, 190), (4, h - 8), (w // 2, h // 2), 2)
        pygame.draw.line(surf, (140, 160, 190), (w // 2, h // 2), (w - 4, h - 12), 2)
        return surf

    def _update_surfaces(self) -> None:
        if self.size:
            self.surface = pygame.transform.smoothscale(self._raw_surface, self.size)
        else:
            self.surface = self._raw_surface
        x, y = int(self.position[0]), int(self.position[1])
        self.rect = pygame.Rect(x, y, *self.surface.get_size())

    def _draw_body(self) -> None:
        self.screen.blit(self.surface, self.position[:2])
        if self.border > 0 and self.border_color:
            pygame.draw.rect(self.screen, self.border_color, self.rect, self.border)
        if self.detect_mouse:
            self.mouse_collision(self.rect, self.get_mouse_pos(), self.draw_hover_effect)

    def draw(self) -> None:
        if not self.visible or self._is_visual_occluded_by_popup(self.rect):
            self.states["is_hovered"] = False
            return
        vp = self._get_clip_rect()
        if isinstance(vp, pygame.Rect):
            if not vp.colliderect(self.rect):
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

    def draw_hover_effect(self) -> None:
        pygame.draw.rect(self.screen, self.hover_color, self.rect, max(2, self.border))

    def change_item(self, config: dict) -> None:
        if "image" in config or "surface" in config:
            self._raw_surface = self._load_surface(config.get("image", config.get("surface")))
        if "size" in config:
            self.size = config["size"]
        if "position" in config:
            pos = config["position"]
            self.position = tuple(pos) if isinstance(pos, (tuple, list)) else pos
        self._update_surfaces()


class ImageButton(Image, ElementBehavior):
    """Interactive image/sprite button supporting hover, click tint/border, and commands."""

    def __init__(self, config: dict) -> None:
        if type(self) is ImageButton:
            validate_config_keys("ImageButton", config, _IMAGE_BUTTON_KEYS)
        Image.__init__(self, config)
        ElementBehavior.__init__(self, config)
        self.pressed_color: tuple = normalize_color(config.get("pressed_color", (135, 206, 235)))

    def events(self, event: pygame.event.Event) -> bool:
        return self.handle_button_event(event)

    def draw(self) -> None:
        if not self.visible or self._is_visual_occluded_by_popup(self.rect):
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
                if self.pressed:
                    if self._managed_by_events:
                        self._tick_repeat_hold(self.get_mouse_pos())
                        if self.states.get("active", False):
                            self.draw_pressed_effect()
                    else:
                        self._draw_fallback_poll(self.rect, self.get_mouse_pos())
            finally:
                self.screen.set_clip(prev_clip)
            return

        self._draw_body()
        if self.pressed:
            if self._managed_by_events:
                self._tick_repeat_hold(self.get_mouse_pos())
                if self.states.get("active", False):
                    self.draw_pressed_effect()
            else:
                self._draw_fallback_poll(self.rect, self.get_mouse_pos())

    def draw_pressed_effect(self) -> None:
        pygame.draw.rect(self.screen, self.pressed_color, self.rect, max(3, self.border + 1))
