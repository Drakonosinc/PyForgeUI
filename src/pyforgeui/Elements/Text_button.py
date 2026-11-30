import pygame
from ..Behavior.Element_behavior import ElementBehavior
from ..VisualFX import RetroVisualFX
from .._utils import compute_dt, normalize_color, step_toward, validate_config_keys
from .Text import Text, _TEXT_KEYS

_TEXT_BUTTON_KEYS = _TEXT_KEYS | frozenset({"hover_bg", "stepper_style", "selected"})


class TextButton(Text, ElementBehavior):
    _STEPPER_GLYPHS = {"<", ">", "Λ", "v", "▲", "▼"}

    def __init__(self, config: dict):
        if type(self) is TextButton:
            validate_config_keys("TextButton", config, _TEXT_BUTTON_KEYS)
        cfg = dict(config)
        cfg.setdefault("detect_mouse", True)
        self._hover_anim: float = 0.0
        self._anim_last_tick: int | None = None
        self.hover_bg: bool = cfg.get("hover_bg", True)
        self.stepper_style: bool | None = cfg.get("stepper_style", None)
        self.selected_style: bool | None = cfg.get("selected", None)
        Text.__init__(self, cfg)
        ElementBehavior.__init__(self, cfg)

    def _is_combo_chevron(self) -> bool:
        owner = getattr(self, "_owner_popup", None)
        return owner is not None and getattr(owner, "button_dropdown", None) is self

    def _is_stepper_button(self) -> bool:
        if self.stepper_style is not None:
            return bool(self.stepper_style) and not self._is_combo_chevron()
        return str(self.text).strip() in self._STEPPER_GLYPHS and not self._is_combo_chevron()

    def _draw_modern_backdrop(self) -> None:
        if not self.modern_style or not isinstance(self.rect, pygame.Rect):
            return
        if self._is_combo_chevron():
            return

        is_hovered = bool(self.states.get("is_hovered", False)) and self.detect_mouse
        target = 1.0 if is_hovered else 0.0
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        self._hover_anim = step_toward(self._hover_anim, target, 0.32, dt)

        vis_rect = self.get_visual_rect()

        if self._is_stepper_button():
            RetroVisualFX.draw_stepper_badge(
                self.screen,
                vis_rect,
                hover_progress=self._hover_anim,
                base_color=(56, 189, 248),
                hover_color=self.hover_color,
            )
            return

        if self.hover_bg:
            c_rgb = normalize_color(self.color)
            if self.selected_style is not None:
                is_selected = bool(self.selected_style)
            else:
                is_selected = c_rgb in ((135, 206, 235), (56, 189, 248)) and len(str(self.text).strip()) > 3
            if self._hover_anim > 0.02 or is_selected:
                RetroVisualFX.draw_hover_pill(
                    self.screen,
                    vis_rect,
                    progress=self._hover_anim,
                    hover_color=self.hover_color,
                    accent_color=c_rgb if is_selected else (56, 189, 248),
                    compact=(getattr(self, "_owner_popup", None) is not None),
                    is_selected=is_selected,
                )

    def events(self, event: pygame.event.Event) -> bool:
        return self.handle_button_event(event)

    def _draw_body(self) -> None:
        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()
        if eff_enabled and not suppress_hover and self.detect_mouse and isinstance(self.rect, pygame.Rect):
            self.states["is_hovered"] = (
                not self._is_occluded_by_popup(self.rect, mouse_pos)
                and self.rect.collidepoint(mouse_pos)
            )
        else:
            self.states["is_hovered"] = False

        self._draw_modern_backdrop()
        self._blit_normal()
        if self.detect_mouse:
            self.mouse_collision(self.rect, mouse_pos, self.draw_hover_effect)
        if self.pressed:
            if self._managed_by_events:
                self._tick_repeat_hold(mouse_pos)
                if self.states.get("active", False):
                    self.draw_pressed_effect()
            else:
                self._draw_fallback_poll(self.rect, mouse_pos)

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
                self._draw_body()
            finally:
                self.screen.set_clip(prev_clip)
            return

        self._draw_body()

    def change_item(self, config: dict):
        super().change_item(config)
        self.pressed = config.get("pressed", self.pressed)
