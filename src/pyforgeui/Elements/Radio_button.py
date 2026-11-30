import pygame
from ..Behavior.Element_behavior import ElementBehavior
from .._utils import get_default_font, invoke_callback, normalize_color, validate_config_keys

_RADIO_KEYS = frozenset({
    "font",
    "text",
    "value",
    "radius",
    "selected",
    "color",
    "color_back",
    "active_color",
    "hover_color",
    "border_color",
    "spacing",
    "group",
    "on_change",
})


class RadioGroup:
    """Controller managing mutually exclusive RadioButton instances."""

    def __init__(self, config: dict | None = None) -> None:
        config = config or {}
        self.buttons: list["RadioButton"] = []
        self.selected: "RadioButton | None" = None
        self.on_change = config.get("on_change", None)

    def add(self, button: "RadioButton") -> "RadioButton":
        if button not in self.buttons:
            self.buttons.append(button)
            button.group = self
            if button.selected or self.selected is None:
                self.select(button, trigger_callback=False)
        return button

    def select(self, target: "RadioButton", trigger_callback: bool = True) -> None:
        changed = self.selected is not target
        self.selected = target
        for btn in self.buttons:
            btn.selected = (btn is target)
        if changed and trigger_callback:
            if callable(self.on_change):
                invoke_callback(self.on_change, self.get_value())

    def get_value(self):
        if self.selected is None:
            return None
        return self.selected.value if self.selected.value is not None else self.selected.text

    def set_value(self, value, trigger_callback: bool = True) -> None:
        for btn in self.buttons:
            btn_val = btn.value if btn.value is not None else btn.text
            if btn_val == value or btn.text == value:
                self.select(btn, trigger_callback=trigger_callback)
                return

    def events(self, event: pygame.event.Event) -> bool:
        for btn in reversed(list(self.buttons)):
            if btn.events(event):
                return True
        return False

    def draw(self) -> None:
        for btn in list(self.buttons):
            btn.draw()


class RadioButton(ElementBehavior):
    """Single circular radio option button that can belong to a RadioGroup."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("RadioButton", config, _RADIO_KEYS)
        super().__init__(config)
        self.font: pygame.font.Font = config.get("font") or get_default_font(25)
        self.text: str = str(config.get("text", ""))
        self.value = config.get("value", self.text)
        self.radius: int = config.get("radius", 10)
        self.selected: bool = bool(config.get("selected", False))
        self.color: tuple = normalize_color(config.get("color", (255, 255, 255)))
        self.color_back: tuple = normalize_color(config.get("color_back", (45, 48, 56)))
        self.active_color: tuple = normalize_color(config.get("active_color", (85, 170, 255)))
        self.hover_color: tuple = normalize_color(config.get("hover_color", (255, 199, 51)))
        self.border_color: tuple = normalize_color(config.get("border_color", (180, 185, 195)))
        self.spacing: int = config.get("spacing", 8)
        self.on_change = config.get("on_change", None)
        self.group: RadioGroup | None = None
        self._update_surfaces()
        grp = config.get("group", None)
        if isinstance(grp, RadioGroup):
            grp.add(self)

    def _update_surfaces(self) -> None:
        x, y = int(self.position[0]), int(self.position[1])
        diameter = self.radius * 2
        self.circle_rect = pygame.Rect(x, y, diameter, diameter)
        self._label_surface = self.font.render(self.text, True, self.color) if self.text else None
        self._label_hover_surface = self.font.render(self.text, True, self.hover_color) if self.text else None
        if self._label_surface:
            label_y = y + (diameter - self._label_surface.get_height()) // 2
            self.label_pos = (x + diameter + self.spacing, label_y)
            total_w = diameter + self.spacing + self._label_surface.get_width()
            total_h = max(diameter, self._label_surface.get_height())
            self.rect = pygame.Rect(x, min(y, label_y), total_w, total_h)
        else:
            self.label_pos = (x, y)
            self.rect = self.circle_rect.copy()

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        self.circle_rect.x += dx
        self.circle_rect.y += dy
        self.label_pos = (self.label_pos[0] + dx, self.label_pos[1] + dy)

    def get_value(self) -> bool:
        return self.selected

    def set_value(self, value: bool, trigger_callback: bool = True) -> None:
        if bool(value):
            if self.group is not None:
                was_selected = self.group.selected is self
                self.group.select(self, trigger_callback=trigger_callback)
                if not was_selected and trigger_callback:
                    if callable(self.on_change):
                        invoke_callback(self.on_change, self.value)
                    self.execute_commands(self.value)
            elif not self.selected:
                self.selected = True
                if trigger_callback:
                    if callable(self.on_change):
                        invoke_callback(self.on_change, self.value)
                    self.execute_commands(self.value)
        else:
            if self.selected and self.group is None:
                self.selected = False
                if trigger_callback and callable(self.on_change):
                    invoke_callback(self.on_change, self.value)

    def select(self) -> None:
        if self.group is not None:
            if self.group.selected is self:
                return
            self.group.select(self, trigger_callback=True)
        else:
            if self.selected:
                return
            self.selected = True
        if callable(self.on_change):
            invoke_callback(self.on_change, self.value)
        self.execute_commands(self.value)

    def activate(self) -> None:
        if self._is_effectively_enabled():
            if self.sound_touch:
                self.sound_touch.play(loops=0)
            self.select()

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.get_event_pos(event)
            if self._is_point_allowed(pos, self.rect) and self.rect.collidepoint(pos):
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                self.select()
                return True
        return False

    def _draw_body(self) -> None:
        center = self.circle_rect.center
        pygame.draw.circle(self.screen, self.color_back, center, self.radius)
        pygame.draw.circle(self.screen, self.border_color, center, self.radius, 2)

        if self._label_surface:
            self.screen.blit(self._label_surface, self.label_pos)

        if self.detect_mouse:
            self.mouse_collision(self.rect, self.get_mouse_pos(), self.draw_hover_effect)

        if self.selected:
            pygame.draw.circle(self.screen, self.active_color, center, max(3, self.radius - 4))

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
        pygame.draw.circle(self.screen, self.hover_color, self.circle_rect.center, self.radius, 2)
        if self._label_hover_surface:
            self.screen.blit(self._label_hover_surface, self.label_pos)
