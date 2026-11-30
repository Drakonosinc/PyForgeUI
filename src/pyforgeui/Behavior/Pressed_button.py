import warnings
import pygame
from .._utils import collect_commands, invoke_callback


class PressedButton:
    """Mixin providing click, release, hold-repeat, and command callback execution."""

    def __init__(self, config: dict) -> None:
        self.sound_touch = config.get("sound_touch", None)
        self.pressed: bool = config.get("pressed", True)
        if not hasattr(self, "states") or not isinstance(self.states, dict):
            self.states = {}
        self.states.update({
            "presses_touch": True,
            "click_time": None,
            "active": False,
            **config.get("states", {}),
        })
        self.repeat: bool = config.get("repeat_button", False)
        self.repeat_interval: int = config.get("repeat_interval", 200)
        self.commands: list = collect_commands(config)

    def handle_button_event(self, event: pygame.event.Event, hit_fn=None) -> bool:
        """Primary event-driven click handler: press captures pointer, release inside executes callback."""
        self._managed_by_events = True
        if not getattr(self, "pressed", True) or not self._is_effectively_enabled():
            self.states["active"] = False
            self.states["presses_touch"] = True
            self.states["click_time"] = None
            return False

        check_hit = hit_fn if hit_fn is not None else self.hit_test
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = self.get_event_pos(event)
            if self._is_point_allowed(pos) and check_hit(pos):
                try:
                    now = pygame.time.get_ticks()
                except pygame.error:
                    now = 0
                self.states["active"] = True
                self.states["presses_touch"] = False
                self.states["click_time"] = now
                if self.repeat:
                    if self.sound_touch:
                        self.sound_touch.play(loops=0)
                    self.execute_commands()
                return True
            return False

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.states.get("active", False):
                pos = self.get_event_pos(event)
                self.states["active"] = False
                self.states["presses_touch"] = True
                self.states["click_time"] = None
                if not self.repeat and self._is_point_allowed(pos) and check_hit(pos):
                    if self.sound_touch:
                        self.sound_touch.play(loops=0)
                    self.execute_commands()
                return True
        return False

    def _tick_repeat_hold(self, mouse_pos: tuple[int, int], hit_fn=None) -> bool:
        """Advances hold-repeat ticks during draw() while a repeat button is held down."""
        if not self.repeat or not self.states.get("active", False):
            return False
        if not getattr(self, "pressed", True) or not self._is_effectively_enabled():
            self.states["active"] = False
            self.states["presses_touch"] = True
            self.states["click_time"] = None
            return False
        try:
            pressed_lmb = pygame.mouse.get_pressed()[0]
            now = pygame.time.get_ticks()
        except pygame.error:
            pressed_lmb = False
            now = 0
        if not pressed_lmb:
            self.states["active"] = False
            self.states["presses_touch"] = True
            self.states["click_time"] = None
            return False
        check_hit = hit_fn if hit_fn is not None else self.hit_test
        if self._is_point_allowed(mouse_pos) and check_hit(mouse_pos):
            last_t = self.states.get("click_time")
            if last_t is not None and (now - last_t) >= self.repeat_interval:
                self.states["click_time"] = now
                if self.sound_touch:
                    self.sound_touch.play(loops=0)
                self.execute_commands()
                return True
        return False

    def _draw_fallback_poll(self, rect: pygame.Rect, mouse_pos: tuple[int, int], hit_fn=None) -> None:
        """Backwards-compatible draw-time fallback for legacy callers that do not invoke events()."""
        if getattr(self, "_managed_by_events", False) or not getattr(self, "pressed", True):
            return
        if not self._is_effectively_enabled():
            return
        try:
            pressed = pygame.mouse.get_pressed()
        except pygame.error:
            return
        if pressed[0] and not getattr(self, "_draw_fallback_warned", False):
            self._draw_fallback_warned = True
            warnings.warn(
                f"{self.__class__.__name__}: polling clicks in draw() without calling events() is deprecated and will be removed in 2.0.",
                DeprecationWarning,
                stacklevel=3,
            )
        if hit_fn is not None and not hit_fn(mouse_pos) and not self.states.get("active", False):
            if pressed[0]:
                self.states["presses_touch"] = False
            else:
                self.states["presses_touch"] = True
            return
        self.pressed_button(rect, pressed, mouse_pos)

    def pressed_button(self, rect: pygame.Rect, pressed_mouse: tuple, mouse_pos: tuple[int, int], draw=None, repeat: bool | None = None) -> bool:
        if not self._is_effectively_enabled():
            self.states["active"] = False
            self.states["presses_touch"] = True
            self.states["click_time"] = None
            return False
        if hasattr(self, "_is_occluded_by_popup") and self._is_occluded_by_popup(rect, mouse_pos):
            self.states["active"] = False
            self.states["presses_touch"] = True
            self.states["click_time"] = None
            return False

        fired = False

        def execute(sound=False, active=False, presses=True, time=None, command=True):
            nonlocal fired
            if sound and self.sound_touch:
                self.sound_touch.play(loops=0)
            self.states["active"] = active
            self.states["presses_touch"] = presses
            self.states["click_time"] = None if time is None else time
            if command:
                fired = True
                self.execute_commands()

        repeat = self.repeat if repeat is None else repeat
        try:
            current_time = pygame.time.get_ticks()
        except pygame.error:
            current_time = 0

        if repeat:
            if pressed_mouse[0] and rect.collidepoint(mouse_pos):
                if self.states["presses_touch"] and not self.states["active"]:
                    execute(True, active=True, presses=False, time=current_time, command=True)
                elif self.states["active"] and self.states["click_time"] is not None:
                    if current_time - self.states["click_time"] >= self.repeat_interval:
                        execute(True, active=True, presses=False, time=current_time, command=True)
            else:
                self.states["active"] = False
                if not pressed_mouse[0]:
                    self.states["presses_touch"] = True
                self.states["click_time"] = None
        else:
            if pressed_mouse[0] and rect.collidepoint(mouse_pos) and self.states["presses_touch"]:
                execute(False, True, False, current_time, False)
            elif pressed_mouse[0] and not rect.collidepoint(mouse_pos) and not self.states["active"]:
                self.states["presses_touch"] = False

            if not pressed_mouse[0] and self.states["active"]:
                if rect.collidepoint(mouse_pos):
                    execute(True)
                else:
                    self.states["active"] = False
                    self.states["presses_touch"] = True
            elif not pressed_mouse[0] and not self.states["active"]:
                self.states["presses_touch"] = True

            if pressed_mouse[0] and not rect.collidepoint(mouse_pos) and self.states["active"]:
                self.states["active"], self.states["presses_touch"] = False, True

        if self.states["active"]:
            self.draw_pressed_effect() if draw is None else draw()

        return fired

    def draw_pressed_effect(self) -> None:
        pass

    def execute_commands(self, *args) -> None:
        if callable(self.commands):
            invoke_callback(self.commands, *args)
            return
        for command in list(self.commands):
            if callable(command):
                invoke_callback(command, *args)
