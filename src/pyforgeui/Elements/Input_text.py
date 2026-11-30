import pygame
from ..Behavior.Element_behavior import ElementBehavior
from ..VisualFX import RetroVisualFX
from .._utils import compute_dt, get_default_font, invoke_callback, normalize_color, step_toward, validate_config_keys

_INPUT_KEYS = frozenset({
    "font",
    "text",
    "modern_style",
    "auto_dark_theme",
    "color",
    "color_back",
    "hover_color",
    "pressed_color",
    "border_color",
    "border",
    "width",
    "height",
    "max_length",
    "placeholder",
    "on_change",
    "on_submit",
})


class InputText(ElementBehavior):
    def __init__(self, config: dict):
        validate_config_keys("InputText", config, _INPUT_KEYS)
        super().__init__(config)
        self.font = config.get("font") or get_default_font(25)
        self.text = str(config.get("text", ""))
        self.modern_style: bool = config.get("modern_style", True)
        self.auto_dark_theme: bool = config.get("auto_dark_theme", True)
        raw_color = normalize_color(config.get("color", (0, 0, 0)))
        raw_back = normalize_color(config.get("color_back", (255, 255, 255)))
        if self.modern_style and self.auto_dark_theme and raw_color == (0, 0, 0) and raw_back == (255, 255, 255):
            self.color = (235, 248, 255)
            self.color_back = (12, 20, 40)
        else:
            self.color = raw_color
            self.color_back = raw_back

        self.hover_color = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.pressed_color = normalize_color(config.get("pressed_color", (56, 189, 248)))
        self.border_color = normalize_color(config.get("border_color", (56, 189, 248)))
        self.border = config.get("border", 2)
        self.max_length: int | None = config.get("max_length", None)
        if self.max_length is not None and len(self.text) > int(self.max_length):
            self.text = self.text[: int(self.max_length)]
        self.placeholder: str = str(config.get("placeholder", ""))
        self.on_change = config.get("on_change", None)
        self.on_submit = config.get("on_submit", None)

        if isinstance(self.position, (tuple, list)) and len(self.position) >= 4:
            self.rect = pygame.Rect(*self.position[:4])
        else:
            self.rect = pygame.Rect(
                int(self.position[0]),
                int(self.position[1]),
                int(config.get("width", 200)),
                int(config.get("height", 32)),
            )

        self.cursor_pos: int = len(self.text)
        self._scroll_x: int = 0
        self._hover_anim: float = 0.0
        self._anim_last_tick: int | None = None
        self._last_keydown_text: str | None = None
        self._last_keydown_tick: int = -1000
        self._update_text_surface()
        self._ensure_cursor_visible()

    def _update_text_surface(self):
        if self.modern_style:
            self._text_surface, self._pad, (self._tw, self._th), self._ink_rel = RetroVisualFX.render_text_styled(
                self.font,
                self.text,
                self.color,
                shadow=True,
                glow=True,
                glow_color=(56, 189, 248),
                glow_radius=2,
            )
        else:
            self._text_surface = self.font.render(self.text, True, self.color)
            self._pad = (0, 0)
            self._tw, self._th = self._text_surface.get_size()
            self._ink_rel = self._text_surface.get_bounding_rect()

    def _ensure_cursor_visible(self) -> None:
        inner_w = max(8, self.rect.width - 16)
        cursor_px = self.font.size(self.text[: self.cursor_pos])[0]
        if cursor_px - self._scroll_x > inner_w - 4:
            self._scroll_x = max(0, cursor_px - (inner_w - 4))
        elif cursor_px - self._scroll_x < 0:
            self._scroll_x = max(0, cursor_px)
        max_scroll = max(0, self.font.size(self.text)[0] - (inner_w - 4))
        self._scroll_x = min(self._scroll_x, max_scroll)

    def _cursor_from_x(self, mouse_x: int) -> int:
        rel_x = (mouse_x - (self.rect.x + 8)) + self._scroll_x
        if rel_x <= 0 or not self.text:
            return 0
        prev_w = 0
        for idx in range(1, len(self.text) + 1):
            w = self.font.size(self.text[:idx])[0]
            if rel_x <= (prev_w + w) / 2:
                return idx - 1
            prev_w = w
        return len(self.text)

    @staticmethod
    def _filter_printable(raw: str) -> str:
        return "".join(ch for ch in str(raw) if ch.isprintable() and ord(ch) >= 32 and ch != "\x7f")

    def _notify_change(self) -> None:
        if callable(self.on_change):
            invoke_callback(self.on_change, self.text)

    def _insert_text(self, raw: str) -> bool:
        filtered = self._filter_printable(raw)
        if not filtered:
            return False
        if self.max_length is not None:
            remaining = max(0, int(self.max_length) - len(self.text))
            filtered = filtered[:remaining]
            if not filtered:
                return False
        self.text = self.text[: self.cursor_pos] + filtered + self.text[self.cursor_pos :]
        self.cursor_pos += len(filtered)
        self._update_text_surface()
        self._ensure_cursor_visible()
        self._notify_change()
        return True

    def get_value(self) -> str:
        return self.text

    def set_value(self, value: str, trigger_callback: bool = True) -> None:
        new_text = str(value)
        if self.max_length is not None:
            new_text = new_text[: int(self.max_length)]
        if new_text != self.text:
            self.text = new_text
            self.cursor_pos = min(self.cursor_pos, len(self.text))
            self._update_text_surface()
            self._ensure_cursor_visible()
            if trigger_callback:
                self._notify_change()

    def activate(self) -> None:
        if self._is_effectively_enabled():
            self.states["active"] = True
            self.cursor_pos = len(self.text)
            self._ensure_cursor_visible()

    def cancel_interaction(self) -> None:
        super().cancel_interaction()
        self._last_keydown_text = None

    def change_text(self, event) -> bool:
        if not self._is_effectively_enabled():
            self.states["active"] = False
            return False
        if not self.states.get("active", False):
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                if self.cursor_pos > 0:
                    self.text = self.text[: self.cursor_pos - 1] + self.text[self.cursor_pos :]
                    self.cursor_pos -= 1
                    self._update_text_surface()
                    self._ensure_cursor_visible()
                    self._notify_change()
                return True
            if event.key == pygame.K_DELETE:
                if self.cursor_pos < len(self.text):
                    self.text = self.text[: self.cursor_pos] + self.text[self.cursor_pos + 1 :]
                    self._update_text_surface()
                    self._ensure_cursor_visible()
                    self._notify_change()
                return True
            if event.key == pygame.K_LEFT:
                self.cursor_pos = max(0, self.cursor_pos - 1)
                self._ensure_cursor_visible()
                return True
            if event.key == pygame.K_RIGHT:
                self.cursor_pos = min(len(self.text), self.cursor_pos + 1)
                self._ensure_cursor_visible()
                return True
            if event.key == pygame.K_HOME:
                self.cursor_pos = 0
                self._ensure_cursor_visible()
                return True
            if event.key == pygame.K_END:
                self.cursor_pos = len(self.text)
                self._ensure_cursor_visible()
                return True
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if callable(self.on_submit):
                    invoke_callback(self.on_submit, self.text)
                self.execute_commands(self.text)
                return True
            if event.key == pygame.K_ESCAPE:
                self.states["active"] = False
                return True
            if event.key == pygame.K_TAB:
                self.states["active"] = False
                return False

            raw = getattr(event, "unicode", "")
            filtered = self._filter_printable(raw)
            if filtered:
                try:
                    now = pygame.time.get_ticks()
                except pygame.error:
                    now = 0
                self._last_keydown_text = filtered
                self._last_keydown_tick = now
                self._insert_text(filtered)
                return True
            return False

        if event.type == pygame.TEXTINPUT:
            raw = getattr(event, "text", "")
            filtered = self._filter_printable(raw)
            try:
                now = pygame.time.get_ticks()
            except pygame.error:
                now = 0
            if filtered and filtered == self._last_keydown_text and (now - self._last_keydown_tick) <= 50:
                self._last_keydown_text = None
                return True
            if filtered:
                self._insert_text(filtered)
                return True
            return False

        return False

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            self.states["active"] = False
            return False

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.get_event_pos(event)
            if self._is_point_allowed(pos, self.rect) and self.rect.collidepoint(pos):
                self.states["active"] = True
                self.states["presses_touch"] = False
                self.cursor_pos = self._cursor_from_x(pos[0])
                self._ensure_cursor_visible()
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                return True
            self.states["active"] = False
            return False

        return self.change_text(event)

    def _draw_body(self) -> None:
        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()
        is_active = bool(self.states.get("active", False)) and eff_enabled

        if self.modern_style:
            is_hovered = (
                eff_enabled
                and not suppress_hover
                and self.detect_mouse
                and not self._is_occluded_by_popup(self.rect, mouse_pos)
                and self.rect.collidepoint(mouse_pos)
            )
            target = 1.0 if (is_hovered or is_active) else 0.0
            dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
            self._hover_anim = step_toward(self._hover_anim, target, 0.3, dt)

            if self.detect_mouse:
                self.mouse_collision(self.rect, mouse_pos)
            if self.pressed and not self._managed_by_events:
                self._draw_fallback_poll(self.rect, mouse_pos)

            base_b = self.border_color
            hov_b = self.hover_color
            act_b = self.pressed_color
            rim_col = act_b if is_active else RetroVisualFX.lerp_color(base_b, hov_b, self._hover_anim)

            pad = 4
            surf = pygame.Surface((self.rect.width + pad * 2, self.rect.height + pad * 2), pygame.SRCALPHA)
            local = pygame.Rect(pad, pad, self.rect.width, self.rect.height)

            if self._hover_anim > 0.02 or is_active:
                pygame.draw.rect(surf, (*rim_col, int(65 * max(self._hover_anim, 0.7 if is_active else 0.0))), local.inflate(4, 4), border_radius=6)

            bg_col = (18, 30, 58, 240) if is_active else (12, 20, 40, 225)
            pygame.draw.rect(surf, bg_col, local, border_radius=5)

            shine = pygame.Rect(local.x + 2, local.y + 2, max(1, local.width - 4), max(2, local.height // 3))
            pygame.draw.rect(surf, (255, 255, 255, 16), shine, border_top_left_radius=4, border_top_right_radius=4)

            pygame.draw.rect(surf, (*rim_col, 240), local, self.border, border_radius=5)
            self.screen.blit(surf, (self.rect.x - pad, self.rect.y - pad))

            prev_clip = self.screen.get_clip()
            inner_clip = self.rect.inflate(-6, -2)
            eff_inner = prev_clip.clip(inner_clip) if (prev_clip and prev_clip.width > 0 and prev_clip.height > 0) else inner_clip
            self.screen.set_clip(eff_inner)
            try:
                px, py = self._pad
                tx = self.rect.x + 8 - self._scroll_x
                ty = self.rect.y + (self.rect.height - self._th) // 2 - 1
                self.screen.blit(self._text_surface, (tx - px, ty - py))

                if is_active:
                    try:
                        ticks = pygame.time.get_ticks()
                    except pygame.error:
                        ticks = 0
                    if (ticks // 450) % 2 == 0:
                        cursor_px = self.font.size(self.text[: self.cursor_pos])[0]
                        cx = max(inner_clip.left + 1, min(inner_clip.right - 2, tx + cursor_px))
                        pygame.draw.line(self.screen, rim_col, (cx, self.rect.y + 4), (cx, self.rect.bottom - 4), 2)
            finally:
                self.screen.set_clip(prev_clip)
            return

        pygame.draw.rect(self.screen, self.color_back, self.rect)
        if self.detect_mouse:
            self.mouse_collision(self.rect, mouse_pos)
        if self.pressed and not self._managed_by_events:
            self._draw_fallback_poll(self.rect, mouse_pos)
        input_player = pygame.draw.rect(self.screen, self.border_color, self.rect, self.border)
        prev_clip = self.screen.get_clip()
        inner_clip = self.rect.inflate(-6, -2)
        eff_inner = prev_clip.clip(inner_clip) if (prev_clip and prev_clip.width > 0 and prev_clip.height > 0) else inner_clip
        self.screen.set_clip(eff_inner)
        try:
            tx = input_player.x + 5 - self._scroll_x
            ty = input_player.y + (input_player.height - self._th) // 2
            self.screen.blit(self._text_surface, (tx, ty))
            if is_active:
                try:
                    ticks = pygame.time.get_ticks()
                except pygame.error:
                    ticks = 0
                if (ticks // 450) % 2 == 0:
                    cursor_px = self.font.size(self.text[: self.cursor_pos])[0]
                    cx = max(inner_clip.left + 1, min(inner_clip.right - 2, tx + cursor_px))
                    pygame.draw.line(self.screen, self.color, (cx, self.rect.y + 4), (cx, self.rect.bottom - 4), 2)
        finally:
            self.screen.set_clip(prev_clip)

    def draw(self):
        if not getattr(self, "visible", True) or self._is_visual_occluded_by_popup(self.rect):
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

    def pressed_button(self, rect, pressed_mouse, mouse_pos, draw=None, repeat: bool = None):
        if not self._is_effectively_enabled() or self._is_occluded_by_popup(rect, mouse_pos):
            return False
        if pressed_mouse[0] and self.states["presses_touch"]:
            if rect.collidepoint(mouse_pos):
                self.states["active"] = True
                self.states["presses_touch"] = False
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
            else:
                self.states["active"], self.states["presses_touch"] = False, False
        if not pressed_mouse[0]:
            self.states["presses_touch"] = True
        if self.states["active"] and not self.modern_style:
            self.draw_pressed_effect() if draw is None else draw()
        return False

    def draw_hover_effect(self):
        if self.modern_style:
            return self.rect
        return pygame.draw.rect(self.screen, self.hover_color, self.rect)

    def draw_pressed_effect(self):
        if self.modern_style:
            return self.rect
        return pygame.draw.rect(self.screen, self.pressed_color, self.rect)

    def show_player(self):
        return self.text


Input_text = InputText
