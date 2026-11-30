import pygame
from .Mouse_collision import MouseCollision
from .Pressed_button import PressedButton


class ElementBehavior(MouseCollision, PressedButton):
    """Unified base behavior for all interactive PyForgeUI widgets."""

    _timer_initialized: bool = False
    _custom_event_id: int | None = None

    def __init__(self, config: dict) -> None:
        MouseCollision.__init__(self, config)
        PressedButton.__init__(self, config)
        if "focusable" not in config:
            self.focusable = True
        self._has_explicit_timer = bool(config.get("enable_timer", False))
        self.new_events(time=config.get("time", 500), start_timer=self._has_explicit_timer)

    def events(self, event: pygame.event.Event) -> bool:
        """Process a Pygame event. Returns True if the event was consumed by this widget."""
        self._managed_by_events = True
        return False

    def activate(self) -> None:
        """Programmatic activation hook used by keyboard and gamepad navigation."""
        if self._is_effectively_enabled():
            if self.sound_touch:
                self.sound_touch.play(loops=0)
            self.execute_commands()

    def cancel_interaction(self) -> None:
        """Cancels any in-progress drag, press, focus, or listening state cleanly."""
        self.states["active"] = False
        self.states["presses_touch"] = True
        self.states["click_time"] = None
        if hasattr(self, "dragging"):
            self.dragging = False

    def reactivate_pressed(self, event: pygame.event.Event) -> None:
        if self.EVENT_NEW is not None and event.type == self.EVENT_NEW and not self.states.get("active", False):
            self.states["presses_touch"] = True

    def new_events(self, time: int = 500, start_timer: bool = False) -> None:
        if type(self).define_event is ElementBehavior.define_event:
            if not start_timer:
                self.EVENT_NEW = None
                return
            if ElementBehavior._custom_event_id is None:
                try:
                    cid = pygame.event.custom_type()
                    if cid == pygame.USEREVENT + 1:
                        cid = pygame.event.custom_type()
                    ElementBehavior._custom_event_id = cid
                except pygame.error:
                    ElementBehavior._custom_event_id = pygame.USEREVENT + 20
            self.EVENT_NEW = ElementBehavior._custom_event_id
        else:
            self.EVENT_NEW = pygame.USEREVENT + self.define_event()

        if start_timer and not ElementBehavior._timer_initialized and self.EVENT_NEW is not None:
            pygame.time.set_timer(self.EVENT_NEW, int(time))
            ElementBehavior._timer_initialized = True

    def define_event(self) -> int:
        return 1

    def filter_rects_collision(self, rects: dict, mouse_pos: tuple[int, int], draws: list, option: bool = False) -> None:
        for rect, draw in zip(rects, draws):
            if rects[rect].collidepoint(mouse_pos):
                if option is True:
                    self.pressed_button(rects[rect], pygame.mouse.get_pressed(), mouse_pos, draw)
                else:
                    self.mouse_collision(rects[rect], mouse_pos, draw)
            if all(not rects[r].collidepoint(mouse_pos) for r in rects):
                self.states["detect_hover"], self.states["presses_touch"] = True, True
