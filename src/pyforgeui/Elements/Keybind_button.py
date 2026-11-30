import pygame
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import get_default_font, invoke_callback, normalize_color, validate_config_keys

_KEYBIND_KEYS = frozenset({
    "font",
    "action_label",
    "label",
    "key",
    "width",
    "height",
    "color",
    "color_back",
    "listening_color",
    "hover_color",
    "border_color",
    "allow_gamepad",
    "on_change",
})


class KeybindButton(ElementBehavior):
    """Control-mapping button that listens for the next key or gamepad button press when clicked."""

    _active_listener: "KeybindButton | None" = None

    def __init__(self, config: dict) -> None:
        validate_config_keys("KeybindButton", config, _KEYBIND_KEYS)
        super().__init__(config)
        self.font: pygame.font.Font = config.get("font") or get_default_font(24)
        self.action_label: str = str(config.get("action_label", config.get("label", "")))
        self.key_code: int | str = config.get("key", pygame.K_SPACE)
        self.listening: bool = False
        self.allow_gamepad: bool = config.get("allow_gamepad", True)
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (50, 55, 68)))
        self.listening_color: tuple = normalize_color(config.get("listening_color", (215, 130, 40)))
        self.hover_color: tuple = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.border_color: tuple = normalize_color(config.get("border_color", (160, 165, 175)))
        self.on_change = config.get("on_change", None)
        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            self.rect = pygame.Rect(*self.position[:4])
        else:
            self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), config.get("width", 180), config.get("height", 32))
        self._update_surfaces()

    def get_key_name(self) -> str:
        if isinstance(self.key_code, str):
            return self.key_code.upper()
        return pygame.key.name(self.key_code).upper()

    def _format_display(self) -> str:
        key_txt = "PRESS KEY..." if self.listening else f"[{self.get_key_name()}]"
        return f"{self.action_label}: {key_txt}" if self.action_label else key_txt

    def _update_surfaces(self) -> None:
        txt = self._format_display()
        self._text_surface = self.font.render(txt, True, self.color)
        self._hover_surface = self.font.render(txt, True, self.hover_color)

    def start_listening(self) -> None:
        prev = KeybindButton._active_listener
        if prev is not None and prev is not self:
            try:
                prev.stop_listening()
            except pygame.error:
                prev.listening = False
                KeybindButton._active_listener = None
        KeybindButton._active_listener = self
        if not self.listening:
            self.listening = True
            self._update_surfaces()

    def stop_listening(self) -> None:
        if KeybindButton._active_listener is self:
            KeybindButton._active_listener = None
        if self.listening:
            self.listening = False
            try:
                self._update_surfaces()
            except pygame.error:
                pass

    def cancel_interaction(self) -> None:
        super().cancel_interaction()
        self.stop_listening()

    def set_key(self, key_code: int | str, trigger_callback: bool = True) -> None:
        self.key_code = key_code
        if KeybindButton._active_listener is self:
            KeybindButton._active_listener = None
        self.listening = False
        self._update_surfaces()
        if trigger_callback:
            if callable(self.on_change):
                invoke_callback(self.on_change, self.key_code)
            self.execute_commands(self.key_code)

    def get_value(self) -> int | str:
        return self.key_code

    def set_value(self, key_code: int | str, trigger_callback: bool = True) -> None:
        self.set_key(key_code, trigger_callback=trigger_callback)

    def activate(self) -> None:
        if self._is_effectively_enabled():
            if self.sound_touch:
                self.sound_touch.play(loops=0)
            self.start_listening()

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            self.stop_listening()
            return False

        if self.listening and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.stop_listening()
            else:
                self.set_key(event.key)
            return True

        if self.listening and self.allow_gamepad and event.type == pygame.JOYBUTTONDOWN:
            self.set_key(f"JOY_{event.button}")
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.get_event_pos(event)
            if self._is_point_allowed(pos, self.rect) and self.rect.collidepoint(pos):
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                if self.listening:
                    self.stop_listening()
                else:
                    self.start_listening()
                return True
            if self.listening:
                self.stop_listening()
        return False

    def _draw_body(self) -> None:
        bg = self.listening_color if self.listening else self.color_back
        pygame.draw.rect(self.screen, bg, self.rect, border_radius=4)
        pygame.draw.rect(self.screen, self.border_color, self.rect, 2, border_radius=4)
        tx = self.rect.centerx - self._text_surface.get_width() // 2
        ty = self.rect.centery - self._text_surface.get_height() // 2
        self.screen.blit(self._text_surface, (tx, ty))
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
        pygame.draw.rect(self.screen, self.hover_color, self.rect, 2, border_radius=4)
