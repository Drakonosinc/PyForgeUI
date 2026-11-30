import pygame
from ..Behavior.Mouse_collision import MouseCollision
from .._utils import validate_config_keys

_STACK_KEYS = frozenset({"orientation", "spacing", "padding", "children"})
_GRID_KEYS = frozenset({"columns", "cell_size", "spacing", "spacing_x", "spacing_y", "padding", "children"})


def _get_child_bounds(child) -> pygame.Rect:
    if hasattr(child, "get_bounding_rect"):
        return child.get_bounding_rect()
    rect = getattr(child, "rect", None)
    if isinstance(rect, pygame.Rect):
        return rect
    pos = getattr(child, "position", (0, 0))
    return pygame.Rect(int(pos[0]), int(pos[1]), 0, 0)


class StackLayout(MouseCollision):
    """Automatic vertical or horizontal box layout manager."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("StackLayout", config, _STACK_KEYS)
        super().__init__(config)
        self.orientation: str = config.get("orientation", "vertical").lower()
        self.spacing: int = config.get("spacing", 10)
        self.padding: int = config.get("padding", 8)
        self.children: list = []
        self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), 0, 0)
        self._vis_sig: tuple[bool, ...] = ()
        for child in config.get("children", []):
            self.add_child(child)

    def _sync_visibility_reflow(self) -> None:
        sig = tuple(bool(getattr(c, "visible", True)) for c in self.children)
        if sig != self._vis_sig:
            self.reflow()

    def add_child(self, child):
        if child not in self.children:
            self.children.append(child)
            self.reflow()
        return child

    def remove_child(self, child) -> None:
        if child in self.children:
            self.children.remove(child)
            self.reflow()

    def reflow(self) -> None:
        self._vis_sig = tuple(bool(getattr(c, "visible", True)) for c in self.children)
        x_start = int(self.position[0]) + self.padding
        y_start = int(self.position[1]) + self.padding
        cx, cy = x_start, y_start
        max_w, max_h = 0, 0

        for child in self.children:
            if not getattr(child, "visible", True):
                continue
            if hasattr(child, "set_position"):
                child.set_position(cx, cy)
            bounds = _get_child_bounds(child)
            if bounds.left != cx or bounds.top != cy:
                if hasattr(child, "move"):
                    child.move(cx - bounds.left, cy - bounds.top)
                    bounds = _get_child_bounds(child)
            if self.orientation == "vertical":
                cy += bounds.height + self.spacing
                max_w = max(max_w, bounds.width)
                max_h = cy - y_start - self.spacing
            else:
                cx += bounds.width + self.spacing
                max_h = max(max_h, bounds.height)
                max_w = cx - x_start - self.spacing

        self.rect = pygame.Rect(
            int(self.position[0]),
            int(self.position[1]),
            max(0, max_w + self.padding * 2),
            max(0, max_h + self.padding * 2),
        )

    def get_bounding_rect(self) -> pygame.Rect:
        self._sync_visibility_reflow()
        return self.rect

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        for child in list(self.children):
            if hasattr(child, "move"):
                child.move(dx, dy)

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            return False
        self._sync_visibility_reflow()
        clip_rect = self._get_clip_rect()
        for child in reversed(list(self.children)):
            if not getattr(child, "visible", True) or not hasattr(child, "events"):
                continue
            prev_cr = getattr(child, "_clip_rect", None)
            prev_sc = getattr(child, "_coord_scale", None)
            child._clip_rect = clip_rect
            if self._coord_scale is not None:
                child._coord_scale = self._coord_scale
            child._managed_by_events = True
            try:
                if child.events(event):
                    return True
            finally:
                child._clip_rect = prev_cr
                child._coord_scale = prev_sc
        return False

    def draw(self) -> None:
        if not self.visible:
            return
        self._sync_visibility_reflow()
        parent_disabled = not self._is_effectively_enabled()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        clip_rect = self._get_clip_rect()
        for child in list(self.children):
            if not getattr(child, "visible", True) or not hasattr(child, "draw"):
                continue
            prev_pd = getattr(child, "_parent_disabled", False)
            prev_sh = getattr(child, "_ui_suppress_hover", False)
            prev_cr = getattr(child, "_clip_rect", None)
            prev_sc = getattr(child, "_coord_scale", None)
            child._parent_disabled = prev_pd or parent_disabled
            child._ui_suppress_hover = prev_sh or suppress_hover
            child._clip_rect = clip_rect
            if self._coord_scale is not None:
                child._coord_scale = self._coord_scale
            if self._managed_by_events:
                child._managed_by_events = True
            try:
                child.draw()
            finally:
                child._parent_disabled = prev_pd
                child._ui_suppress_hover = prev_sh
                child._clip_rect = prev_cr
                child._coord_scale = prev_sc


class GridLayout(MouseCollision):
    """Automatic 2D grid layout manager for inventory slots, skill trees, and button matrices."""

    def __init__(self, config: dict) -> None:
        validate_config_keys("GridLayout", config, _GRID_KEYS)
        super().__init__(config)
        self.columns: int = max(1, int(config.get("columns", 3)))
        self.cell_size: tuple[int, int] | None = config.get("cell_size", None)
        self.spacing_x: int = config.get("spacing_x", config.get("spacing", 10))
        self.spacing_y: int = config.get("spacing_y", config.get("spacing", 10))
        self.padding: int = config.get("padding", 8)
        self.children: list = []
        self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), 0, 0)
        self._vis_sig: tuple[bool, ...] = ()
        for child in config.get("children", []):
            self.add_child(child)

    def _sync_visibility_reflow(self) -> None:
        sig = tuple(bool(getattr(c, "visible", True)) for c in self.children)
        if sig != self._vis_sig:
            self.reflow()

    def add_child(self, child):
        if child not in self.children:
            self.children.append(child)
            self.reflow()
        return child

    def remove_child(self, child) -> None:
        if child in self.children:
            self.children.remove(child)
            self.reflow()

    def reflow(self) -> None:
        self._vis_sig = tuple(bool(getattr(c, "visible", True)) for c in self.children)
        x0 = int(self.position[0]) + self.padding
        y0 = int(self.position[1]) + self.padding
        visible_children = [c for c in self.children if getattr(c, "visible", True)]

        if self.cell_size:
            cw, ch = self.cell_size
        else:
            cw, ch = 0, 0
            for child in visible_children:
                b = _get_child_bounds(child)
                cw = max(cw, b.width)
                ch = max(ch, b.height)
            if cw == 0 and ch == 0:
                cw, ch = 64, 32

        for idx, child in enumerate(visible_children):
            row = idx // self.columns
            col = idx % self.columns
            cx = x0 + col * (cw + self.spacing_x)
            cy = y0 + row * (ch + self.spacing_y)
            if hasattr(child, "set_position"):
                child.set_position(cx, cy)
            bounds = _get_child_bounds(child)
            if bounds.left != cx or bounds.top != cy:
                if hasattr(child, "move"):
                    child.move(cx - bounds.left, cy - bounds.top)

        rows = (len(visible_children) + self.columns - 1) // self.columns if visible_children else 0
        cols = min(len(visible_children), self.columns) if visible_children else 0
        total_w = cols * cw + max(0, cols - 1) * self.spacing_x + self.padding * 2
        total_h = rows * ch + max(0, rows - 1) * self.spacing_y + self.padding * 2
        self.rect = pygame.Rect(int(self.position[0]), int(self.position[1]), total_w, total_h)

    def get_bounding_rect(self) -> pygame.Rect:
        self._sync_visibility_reflow()
        return self.rect

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        super().move(dx, dy)
        for child in list(self.children):
            if hasattr(child, "move"):
                child.move(dx, dy)

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            return False
        self._sync_visibility_reflow()
        clip_rect = self._get_clip_rect()
        for child in reversed(list(self.children)):
            if not getattr(child, "visible", True) or not hasattr(child, "events"):
                continue
            prev_cr = getattr(child, "_clip_rect", None)
            prev_sc = getattr(child, "_coord_scale", None)
            child._clip_rect = clip_rect
            if self._coord_scale is not None:
                child._coord_scale = self._coord_scale
            child._managed_by_events = True
            try:
                if child.events(event):
                    return True
            finally:
                child._clip_rect = prev_cr
                child._coord_scale = prev_sc
        return False

    def draw(self) -> None:
        if not self.visible:
            return
        self._sync_visibility_reflow()
        parent_disabled = not self._is_effectively_enabled()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        clip_rect = self._get_clip_rect()
        for child in list(self.children):
            if not getattr(child, "visible", True) or not hasattr(child, "draw"):
                continue
            prev_pd = getattr(child, "_parent_disabled", False)
            prev_sh = getattr(child, "_ui_suppress_hover", False)
            prev_cr = getattr(child, "_clip_rect", None)
            prev_sc = getattr(child, "_coord_scale", None)
            child._parent_disabled = prev_pd or parent_disabled
            child._ui_suppress_hover = prev_sh or suppress_hover
            child._clip_rect = clip_rect
            if self._coord_scale is not None:
                child._coord_scale = self._coord_scale
            if self._managed_by_events:
                child._managed_by_events = True
            try:
                child.draw()
            finally:
                child._parent_disabled = prev_pd
                child._ui_suppress_hover = prev_sh
                child._clip_rect = prev_cr
                child._coord_scale = prev_sc
