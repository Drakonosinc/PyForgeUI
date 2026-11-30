import pygame
from ..Behavior.Mouse_collision import MouseCollision
from ..VisualFX import RetroVisualFX
from .._utils import get_default_font, normalize_color, validate_config_keys

_TEXT_KEYS = frozenset({
    "font",
    "text",
    "color",
    "hover_color",
    "color2",
    "modern_style",
    "shadow",
    "glow",
    "hover_glow",
    "highlight_second_line",
    "auto_accent_glow",
})

_ACCENT_COLORS = frozenset({(135, 206, 235), (56, 189, 248), (255, 199, 51), (255, 0, 0)})


class Text(MouseCollision):
    def __init__(self, config: dict):
        if type(self) is Text:
            validate_config_keys("Text", config, _TEXT_KEYS)
        cfg = dict(config)
        if type(self) is Text:
            cfg.setdefault("detect_mouse", False)
        MouseCollision.__init__(self, cfg)
        self.font = cfg.get("font") or get_default_font(25)
        self.text = str(cfg.get("text", ""))
        self.color = normalize_color(cfg.get("color", (255, 255, 255)))
        self.hover_color = normalize_color(cfg.get("hover_color", cfg.get("color2", (255, 199, 51))))
        self.modern_style: bool = cfg.get("modern_style", True)
        self.shadow: bool = cfg.get("shadow", True)
        self._explicit_glow: bool = "glow" in cfg
        self.glow: bool = cfg.get("glow", False)
        self.hover_glow: bool = cfg.get("hover_glow", True)
        self.auto_accent_glow: bool = cfg.get("auto_accent_glow", True)
        self.highlight_second_line: bool = cfg.get("highlight_second_line", ("\n" in self.text and not self.detect_mouse))
        self._pad = (0, 0)
        self._hover_pad = (0, 0)
        self._ink_rel = pygame.Rect(0, 0, 0, 0)
        self._update_surfaces()

    def _update_surfaces(self):
        text_str = str(self.text)
        x, y = int(self.position[0]), int(self.position[1])
        if self.modern_style:
            has_multiline_val = "\n" in text_str and not self.detect_mouse
            is_accent = (not self._explicit_glow) and self.auto_accent_glow and (normalize_color(self.color) in _ACCENT_COLORS)
            self._text_surface, self._pad, (bw, bh), self._ink_rel = RetroVisualFX.render_text_styled(
                self.font,
                text_str,
                self.color,
                shadow=self.shadow,
                glow=self.glow or is_accent,
                glow_color=self.color,
                glow_radius=3,
                highlight_second_line=has_multiline_val,
            )
            self._hover_surface, self._hover_pad, _, _ = RetroVisualFX.render_text_styled(
                self.font,
                text_str,
                self.hover_color,
                shadow=self.shadow,
                glow=self.hover_glow,
                glow_color=self.hover_color,
                glow_radius=4,
                highlight_second_line=has_multiline_val,
            )
            self.rect = pygame.Rect(x, y, bw, bh)
        else:
            self._text_surface = self.font.render(text_str, True, self.color)
            self._hover_surface = self.font.render(text_str, True, self.hover_color)
            self._pad = (0, 0)
            self._hover_pad = (0, 0)
            self._ink_rel = self._text_surface.get_bounding_rect()
            self.rect = pygame.Rect(x, y, *self._text_surface.get_size())

    def get_visual_rect(self) -> pygame.Rect:
        """Returns the tight visual bounding rectangle of the rendered ink glyphs at the current position."""
        if hasattr(self, "_ink_rel") and isinstance(self._ink_rel, pygame.Rect) and self._ink_rel.width > 0:
            return pygame.Rect(
                int(self.position[0]) + self._ink_rel.x,
                int(self.position[1]) + self._ink_rel.y,
                self._ink_rel.width,
                self._ink_rel.height,
            )
        return self.rect if isinstance(self.rect, pygame.Rect) else self.get_bounding_rect()

    def get_value(self) -> str:
        return str(self.text)

    def set_value(self, text: str) -> None:
        self.text = str(text)
        self._update_surfaces()

    def _blit_normal(self):
        px, py = self._pad
        self.screen.blit(self._text_surface, (int(self.position[0]) - px, int(self.position[1]) - py))

    def draw(self):
        if not getattr(self, "visible", True):
            return
        if self._is_visual_occluded_by_popup(self.rect if isinstance(self.rect, pygame.Rect) else None):
            self.states["is_hovered"] = False
            if "active" in self.states:
                self.states["active"] = False
            return
        vp = self._get_clip_rect()
        if isinstance(vp, pygame.Rect):
            if isinstance(self.rect, pygame.Rect) and not vp.colliderect(self.rect):
                self.states["is_hovered"] = False
                if "active" in self.states:
                    self.states["active"] = False
                return
            prev_clip = self.screen.get_clip()
            eff = prev_clip.clip(vp) if (prev_clip and prev_clip.width > 0 and prev_clip.height > 0) else vp
            self.screen.set_clip(eff)
            try:
                self._blit_normal()
                if self.detect_mouse:
                    self.mouse_collision(self.rect, self.get_mouse_pos(), self.draw_hover_effect)
            finally:
                self.screen.set_clip(prev_clip)
            return
        self._blit_normal()
        if self.detect_mouse:
            self.mouse_collision(self.rect, self.get_mouse_pos(), self.draw_hover_effect)

    def draw_hover_effect(self):
        hx, hy = self._hover_pad
        return self.screen.blit(self._hover_surface, (int(self.position[0]) - hx, int(self.position[1]) - hy))

    def change_item(self, config: dict):
        pos = config.get("position", self.position)
        self.position = tuple(pos) if isinstance(pos, (tuple, list)) else pos
        if "color" in config:
            self.color = normalize_color(config["color"])
        if "hover_color" in config or "color2" in config:
            self.hover_color = normalize_color(config.get("hover_color", config.get("color2", self.hover_color)))
        if "text" in config:
            self.text = str(config["text"])
        self.detect_mouse = config.get("detect_mouse", self.detect_mouse)
        self._update_surfaces()
