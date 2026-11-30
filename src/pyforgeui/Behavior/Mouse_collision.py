import pygame

_ANCHOR_X = {
    "top_left": 0.0,
    "center_left": 0.0,
    "bottom_left": 0.0,
    "top_center": 0.5,
    "center": 0.5,
    "bottom_center": 0.5,
    "top_right": 1.0,
    "center_right": 1.0,
    "bottom_right": 1.0,
}

_ANCHOR_Y = {
    "top_left": 0.0,
    "top_center": 0.0,
    "top_right": 0.0,
    "center_left": 0.5,
    "center": 0.5,
    "center_right": 0.5,
    "bottom_left": 1.0,
    "bottom_center": 1.0,
    "bottom_right": 1.0,
}


class MouseCollision:
    """Mixin/Base providing hover detection, coordinate translation, clipping, and spatial geometry."""

    _active_popup = None
    _popup_block_until_release: bool = False
    _popup_closed_tick: int = -1000
    _popup_closed_rect: pygame.Rect | None = None
    _popup_closed_screen = None
    _deferred_popup_overlay: bool = False

    @classmethod
    def _is_popup_alive(cls, popup) -> bool:
        if popup is None:
            return False
        if not getattr(popup, "is_dropdown_open", False) or not getattr(popup, "visible", True):
            return False
        font = getattr(popup, "font", None)
        if font is not None:
            try:
                font.get_height()
            except pygame.error:
                return False
        return True

    @classmethod
    def set_active_popup(cls, popup) -> None:
        if cls._active_popup is not None and cls._active_popup is not popup:
            prev = cls._active_popup
            cls._active_popup = None
            if cls._is_popup_alive(prev) and getattr(prev, "is_dropdown_open", False):
                try:
                    prev.close_dropdown(block_click=False)
                except pygame.error:
                    prev._is_dropdown_open = False
        cls._active_popup = popup

    @classmethod
    def clear_active_popup(cls, popup=None, block_click: bool = False) -> None:
        target = popup if popup is not None else cls._active_popup
        if target is not None and hasattr(target, "get_total_interactive_rect") and cls._is_popup_alive(target):
            try:
                cls._popup_closed_rect = target.get_total_interactive_rect()
                cls._popup_closed_screen = getattr(target, "screen", None)
            except (pygame.error, AttributeError, TypeError):
                cls._popup_closed_rect = None
                cls._popup_closed_screen = None
        if popup is None or cls._active_popup is popup:
            cls._active_popup = None
        if block_click:
            cls._popup_block_until_release = True
            try:
                cls._popup_closed_tick = pygame.time.get_ticks()
            except pygame.error:
                cls._popup_closed_tick = 0

    @classmethod
    def get_active_popup(cls):
        popup = cls._active_popup
        if popup is not None:
            if not cls._is_popup_alive(popup):
                cls._active_popup = None
                return None
            last_tick = getattr(popup, "_last_draw_tick", None)
            if last_tick is not None:
                try:
                    now = pygame.time.get_ticks()
                    if now < last_tick:
                        popup._is_dropdown_open = False
                        cls._active_popup = None
                        return None
                    if (now - last_tick) > 250 and not getattr(popup, "_managed_by_events", False):
                        popup._is_dropdown_open = False
                        cls._active_popup = None
                        return None
                except (pygame.error, TypeError):
                    pass
        return popup

    def _is_visual_occluded_by_popup(self, check_rect: pygame.Rect | None = None) -> bool:
        popup = MouseCollision.get_active_popup()
        owner = getattr(self, "_owner_popup", None)
        if popup is None or owner is popup or self is popup:
            return False
        if MouseCollision._deferred_popup_overlay:
            return False
        if getattr(self, "screen", None) is not getattr(popup, "screen", None):
            return False
        overlay_rect = popup.get_dropdown_overlay_rect() if hasattr(popup, "get_dropdown_overlay_rect") else None
        if not isinstance(overlay_rect, pygame.Rect):
            return False
        rect_to_check = check_rect if isinstance(check_rect, pygame.Rect) else self.get_bounding_rect()
        if isinstance(rect_to_check, pygame.Rect) and rect_to_check.width > 0 and rect_to_check.height > 0:
            return overlay_rect.colliderect(rect_to_check)
        return False

    def _get_clip_rect(self) -> pygame.Rect | None:
        clip_rect = getattr(self, "_clip_rect", None)
        scroll_owner = getattr(self, "_scroll_owner", None)
        if scroll_owner is not None and hasattr(scroll_owner, "get_viewport_rect"):
            vp = scroll_owner.get_viewport_rect()
        else:
            vp = getattr(self, "_scroll_viewport", None)

        if isinstance(clip_rect, pygame.Rect) and isinstance(vp, pygame.Rect):
            return clip_rect.clip(vp)
        if isinstance(clip_rect, pygame.Rect):
            return clip_rect
        if isinstance(vp, pygame.Rect):
            return vp
        return None

    def _is_occluded_by_popup(self, check_rect: pygame.Rect | None = None, mouse_pos: tuple[int, int] | None = None) -> bool:
        try:
            pressed = pygame.mouse.get_pressed()[0]
            now = pygame.time.get_ticks()
        except pygame.error:
            pressed = False
            now = 0

        if now < MouseCollision._popup_closed_tick:
            MouseCollision._popup_block_until_release = False
            MouseCollision._popup_closed_rect = None
            MouseCollision._popup_closed_screen = None

        if not pressed and MouseCollision._popup_block_until_release and (now - MouseCollision._popup_closed_tick) > 45:
            MouseCollision._popup_block_until_release = False

        popup = MouseCollision.get_active_popup()
        owner = getattr(self, "_owner_popup", None)
        is_owned_by_active = (popup is not None) and (owner is popup or self is popup)

        if (
            not getattr(self, "_managed_by_events", False)
            and not is_owned_by_active
            and isinstance(MouseCollision._popup_closed_rect, pygame.Rect)
            and getattr(self, "screen", None) is MouseCollision._popup_closed_screen
        ):
            if MouseCollision._popup_block_until_release or (now - MouseCollision._popup_closed_tick) <= 45:
                if mouse_pos is not None and MouseCollision._popup_closed_rect.collidepoint(mouse_pos):
                    return True
                rect_to_check = check_rect if isinstance(check_rect, pygame.Rect) else self.get_bounding_rect()
                if isinstance(rect_to_check, pygame.Rect) and MouseCollision._popup_closed_rect.colliderect(rect_to_check):
                    return True

        if popup is None or is_owned_by_active:
            vp = self._get_clip_rect()
            if isinstance(vp, pygame.Rect):
                if vp.width <= 0 or vp.height <= 0:
                    return True
                if mouse_pos is not None and not vp.collidepoint(mouse_pos):
                    return True
                rect_to_check = check_rect if isinstance(check_rect, pygame.Rect) else self.get_bounding_rect()
                if isinstance(rect_to_check, pygame.Rect) and not vp.colliderect(rect_to_check):
                    return True
            return False

        if getattr(self, "screen", None) is not getattr(popup, "screen", None):
            return False

        overlay_rect = popup.get_dropdown_overlay_rect() if hasattr(popup, "get_dropdown_overlay_rect") else None
        if isinstance(overlay_rect, pygame.Rect):
            if mouse_pos is not None and overlay_rect.collidepoint(mouse_pos):
                return True
            rect_to_check = check_rect if isinstance(check_rect, pygame.Rect) else self.get_bounding_rect()
            if isinstance(rect_to_check, pygame.Rect) and rect_to_check.width > 0 and rect_to_check.height > 0:
                if overlay_rect.colliderect(rect_to_check):
                    return True
        return False

    def __init__(self, config: dict) -> None:
        self.screen: pygame.Surface = config["screen"]
        self.window = config.get("window", None)
        self.id: str | None = config.get("id", None)
        pos = config.get("position", (0, 0))
        if isinstance(pos, pygame.Rect):
            self.position: tuple = (pos.x, pos.y, pos.width, pos.height)
        elif isinstance(pos, (tuple, list)):
            self.position = tuple(pos)
        else:
            self.position = pos
        self.sound_hover = config.get("sound_hover", None)
        self.detect_mouse: bool = config.get("detect_mouse", True)
        self.visible: bool = config.get("visible", True)
        self.enabled: bool = config.get("enabled", True)
        self.tooltip_text: str | None = config.get("tooltip", None)
        self.focusable: bool = config.get("focusable", False)
        self.anchor: str | None = config.get("anchor", None)
        self._anchor_screen_size: tuple[int, int] = self.screen.get_size()
        self._parent_disabled: bool = False
        self._ui_suppress_hover: bool = False
        self._clip_rect: pygame.Rect | None = None
        self._scroll_viewport: pygame.Rect | None = None
        self._scroll_owner = None
        self._managed_by_events: bool = False
        self._draw_fallback_warned: bool = False
        self._coord_scale: tuple[float, float] | None = None
        if not hasattr(self, "states") or not isinstance(self.states, dict):
            self.states = {}
        self.states.update({"detect_hover": True, "is_hovered": False, **config.get("states", {})})

    def _is_effectively_enabled(self) -> bool:
        return bool(self.visible and self.enabled and not getattr(self, "_parent_disabled", False))

    def _is_point_allowed(self, pos: tuple[int, int], check_rect: pygame.Rect | None = None) -> bool:
        if not self._is_effectively_enabled():
            return False
        if self._is_occluded_by_popup(check_rect, pos):
            return False
        return True

    def get_mouse_pos(self) -> tuple[int, int]:
        if self.window is not None:
            pos = self.window.get_mouse_pos()
        else:
            pos = pygame.mouse.get_pos()
        scale = getattr(self, "_coord_scale", None)
        if scale is not None:
            return (int(pos[0] * scale[0]), int(pos[1] * scale[1]))
        return pos

    def get_event_pos(self, event: pygame.event.Event | None = None) -> tuple[int, int]:
        """Returns event pointer position translated into UI coordinates (handling window scaling)."""
        scale = getattr(self, "_coord_scale", None)
        if self.window is not None:
            if event is not None and hasattr(event, "pos"):
                for method_name in ("translate_pos", "convert_pos", "to_logical", "map_pos", "screen_to_virtual"):
                    fn = getattr(self.window, method_name, None)
                    if callable(fn):
                        pos = tuple(fn(event.pos))
                        return (int(pos[0] * scale[0]), int(pos[1] * scale[1])) if scale is not None else pos
            return self.get_mouse_pos()
        if event is not None and hasattr(event, "pos"):
            pos = event.pos
            return (int(pos[0] * scale[0]), int(pos[1] * scale[1])) if scale is not None else pos
        return self.get_mouse_pos()

    def hit_test(self, pos: tuple[int, int]) -> bool:
        """Returns True if pos lies inside the interactive area of this element."""
        bounds = self.get_bounding_rect()
        return isinstance(bounds, pygame.Rect) and bounds.collidepoint(pos)

    def get_bounding_rect(self) -> pygame.Rect:
        """Returns a single bounding pygame.Rect for layout and container calculations."""
        rect_attr = getattr(self, "rect", None)
        if isinstance(rect_attr, pygame.Rect):
            return rect_attr
        if isinstance(rect_attr, dict):
            rects = []
            for v in rect_attr.values():
                if isinstance(v, pygame.Rect):
                    rects.append(v)
                elif hasattr(v, "get_bounding_rect"):
                    rects.append(v.get_bounding_rect())
                elif hasattr(v, "rect") and isinstance(v.rect, pygame.Rect):
                    rects.append(v.rect)
            if rects:
                base = rects[0].copy()
                for r in rects[1:]:
                    base.union_ip(r)
                return base
        if isinstance(self.position, pygame.Rect):
            return self.position
        if isinstance(self.position, (tuple, list)):
            if len(self.position) >= 4 and isinstance(self.position[0], (int, float)):
                return pygame.Rect(int(self.position[0]), int(self.position[1]), int(self.position[2]), int(self.position[3]))
            if len(self.position) == 2 and isinstance(self.position[0], (int, float)):
                return pygame.Rect(int(self.position[0]), int(self.position[1]), 0, 0)
        return pygame.Rect(0, 0, 0, 0)

    def move(self, dx: int, dy: int) -> None:
        """Translates this element and any nested rects/children by (dx, dy)."""
        if dx == 0 and dy == 0:
            return
        if isinstance(self.position, pygame.Rect):
            self.position.move_ip(dx, dy)
        elif isinstance(self.position, (tuple, list)) and self.position:
            if isinstance(self.position[0], (tuple, list)):
                self.position = [(p[0] + dx, p[1] + dy) for p in self.position]
                if hasattr(self, "hover_position") and isinstance(self.hover_position, (tuple, list)):
                    self.hover_position = [(p[0] + dx, p[1] + dy) for p in self.hover_position]
            elif len(self.position) == 2:
                self.position = (self.position[0] + dx, self.position[1] + dy)
            elif len(self.position) >= 4:
                self.position = (self.position[0] + dx, self.position[1] + dy, *self.position[2:])

        self._translate_rect_obj(getattr(self, "rect", None), dx, dy)

    @classmethod
    def _translate_rect_obj(cls, obj, dx: int, dy: int) -> None:
        if isinstance(obj, pygame.Rect):
            obj.x += dx
            obj.y += dy
        elif isinstance(obj, dict):
            for v in obj.values():
                if isinstance(v, (pygame.Rect, dict)):
                    cls._translate_rect_obj(v, dx, dy)
                elif hasattr(v, "move"):
                    v.move(dx, dy)

    def set_position(self, x: int, y: int) -> None:
        """Moves the element so its top-left corner is at (x, y)."""
        if isinstance(self.position, pygame.Rect):
            dx = int(x - self.position.x)
            dy = int(y - self.position.y)
        elif isinstance(self.position, (tuple, list)) and self.position and isinstance(self.position[0], (int, float)):
            dx = int(x - self.position[0])
            dy = int(y - self.position[1])
        else:
            bounds = self.get_bounding_rect()
            dx = int(x - bounds.x)
            dy = int(y - bounds.y)
        self.move(dx, dy)

    def apply_anchor(self, new_size: tuple[int, int]) -> None:
        """Repositions anchored elements when the target surface resizes."""
        if not self.anchor:
            self._anchor_screen_size = tuple(new_size)
            return
        key = str(self.anchor).lower()
        fx = _ANCHOR_X.get(key, 0.0)
        fy = _ANCHOR_Y.get(key, 0.0)
        old_w, old_h = self._anchor_screen_size
        new_w, new_h = int(new_size[0]), int(new_size[1])
        dx = int(round((new_w - old_w) * fx))
        dy = int(round((new_h - old_h) * fy))
        if dx != 0 or dy != 0:
            self.move(dx, dy)
        self._anchor_screen_size = (new_w, new_h)

    def mouse_collision(self, rect: pygame.Rect, mouse_pos: tuple[int, int], draw=None) -> bool:
        if (
            not self._is_effectively_enabled()
            or getattr(self, "_ui_suppress_hover", False)
            or self._is_occluded_by_popup(rect, mouse_pos)
        ):
            self.states["is_hovered"] = False
            self.states["detect_hover"] = True
            return False
        if rect.collidepoint(mouse_pos):
            self.states["is_hovered"] = True
            self.draw_hover_effect() if draw is None else draw()
            if self.states["detect_hover"]:
                if self.sound_hover:
                    self.sound_hover.play(loops=0)
                self.states["detect_hover"] = False
            return True
        self.states["is_hovered"] = False
        self.states["detect_hover"] = True
        return False

    def draw_hover_effect(self):
        raise NotImplementedError
