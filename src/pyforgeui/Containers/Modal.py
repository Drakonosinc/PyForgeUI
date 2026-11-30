import pygame
from .Panel import Panel
from .._utils import validate_config_keys, wrap_text_lines

_MODAL_KEYS = frozenset({
    "font",
    "title",
    "text",
    "draggable",
    "clip_children",
    "opaque",
    "clamp_to_screen",
    "color",
    "color_back",
    "header_color",
    "border_color",
    "hover_color",
    "border",
    "border_radius",
    "header_height",
    "width",
    "height",
    "children",
    "modern_style",
    "message",
    "overlay_alpha",
    "block_background",
    "confirm_text",
    "cancel_text",
    "on_confirm",
    "on_cancel",
})


class Modal(Panel):
    """Modal dialog box with backdrop dimming, input blocking, word-wrapped message, and action buttons."""

    _open_counter: int = 0

    def __init__(self, config: dict) -> None:
        cfg = dict(config)
        if type(self) is Modal:
            validate_config_keys("Modal", cfg, _MODAL_KEYS)
        screen_w, screen_h = cfg["screen"].get_size()
        w = cfg.get("width", 360)
        h = cfg.get("height", 180)
        self._auto_centered = "position" not in cfg
        if self._auto_centered:
            cfg["position"] = ((screen_w - w) // 2, (screen_h - h) // 2, w, h)
        cfg.setdefault("visible", False)
        cfg.setdefault("draggable", True)
        cfg.setdefault("opaque", True)
        super().__init__(cfg)

        self._open_order: int = 0
        self.message: str = cfg.get("message", "")
        self.overlay_alpha: int = cfg.get("overlay_alpha", 150)
        self.block_background: bool = cfg.get("block_background", True)
        self.on_confirm = cfg.get("on_confirm", None)
        self.on_cancel = cfg.get("on_cancel", None)

        from ..Elements_Factory import ElementsFactory
        self.factory = ElementsFactory({
            "screen": self.screen,
            "window": self.window,
            "font": self.font,
            "color": self.color,
            "hover_color": cfg.get("hover_color", (255, 199, 51)),
            "sound_hover": self.sound_hover,
            "sound_touch": self.sound_touch,
            "modern_style": self.modern_style,
        })

        self._overlay_surface = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        self._overlay_surface.fill((0, 0, 0, self.overlay_alpha))

        confirm_text = cfg.get("confirm_text", "OK")
        cancel_text = cfg.get("cancel_text", "Cancel")
        self.confirm_button = None
        self.cancel_button = None

        if confirm_text:
            self.confirm_button = self.factory.create_TextButton({
                "position": (0, 0),
                "text": confirm_text,
                "command1": self._handle_confirm,
            })
            self.add_child(self.confirm_button)
        if cancel_text:
            self.cancel_button = self.factory.create_TextButton({
                "position": (0, 0),
                "text": cancel_text,
                "command1": self._handle_cancel,
            })
            self.add_child(self.cancel_button)

        self._layout_modal_contents()

    def _layout_modal_contents(self) -> None:
        gap = 28
        btn_widths = []
        btn_heights = []
        for btn in (self.confirm_button, self.cancel_button):
            if btn is not None:
                b = btn.get_bounding_rect()
                btn_widths.append(b.width)
                btn_heights.append(b.height)

        combined_btn_w = sum(btn_widths) + (gap if len(btn_widths) == 2 else 0)
        max_btn_h = max(btn_heights, default=24)

        if combined_btn_w + 48 > self.rect.width:
            self.rect.width = combined_btn_w + 48

        max_msg_w = max(40, self.rect.width - 32)
        lines = wrap_text_lines(self.font, self.message, max_msg_w) if self.message else []
        self._msg_surfaces = [self.font.render(line, True, self.color) for line in lines]

        msg_h = sum(s.get_height() + 4 for s in self._msg_surfaces)
        min_h = self.header_height + 20 + msg_h + 24 + max_btn_h + 18
        if min_h > self.rect.height:
            self.rect.height = min_h

        if self._auto_centered:
            scr_w, scr_h = self.screen.get_size()
            self.rect.x = (scr_w - self.rect.width) // 2
            self.rect.y = (scr_h - self.rect.height) // 2

        self.position = (self.rect.x, self.rect.y, self.rect.width, self.rect.height)
        self.header_rect = pygame.Rect(
            self.rect.x,
            self.rect.y,
            self.rect.width,
            self.header_height if self.header_height > 0 else 28,
        )

        btn_y = self.rect.bottom - max_btn_h - 14
        if self.confirm_button is not None and self.cancel_button is not None:
            c_w = self.confirm_button.get_bounding_rect().width
            x_w = self.cancel_button.get_bounding_rect().width
            start_x = self.rect.centerx - (c_w + gap + x_w) // 2
            self.confirm_button.set_position(start_x, btn_y)
            self.cancel_button.set_position(start_x + c_w + gap, btn_y)
        elif self.confirm_button is not None:
            c_w = self.confirm_button.get_bounding_rect().width
            self.confirm_button.set_position(self.rect.centerx - c_w // 2, btn_y)
        elif self.cancel_button is not None:
            x_w = self.cancel_button.get_bounding_rect().width
            self.cancel_button.set_position(self.rect.centerx - x_w // 2, btn_y)

    def _deactivate_children(self) -> None:
        for child in list(self.children):
            if getattr(child, "is_dropdown_open", False) and hasattr(child, "close_dropdown"):
                child.close_dropdown(block_click=False)
            if hasattr(child, "stop_listening"):
                child.stop_listening()
            if hasattr(child, "cancel_interaction"):
                child.cancel_interaction()
            if hasattr(child, "states") and isinstance(child.states, dict):
                child.states["active"] = False
                child.states["is_hovered"] = False

    def _handle_confirm(self) -> None:
        self.close()
        if callable(self.on_confirm):
            self.on_confirm()

    def _handle_cancel(self) -> None:
        self.close()
        if callable(self.on_cancel):
            self.on_cancel()

    def open(self) -> None:
        Modal._open_counter += 1
        self._open_order = Modal._open_counter
        self.visible = True

    def close(self) -> None:
        self.visible = False
        self.dragging = False
        self._deactivate_children()

    def events(self, event: pygame.event.Event) -> bool:
        if not self._is_effectively_enabled():
            return False
        if super().events(event):
            return True
        if self.block_background and event.type in (
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
            pygame.MOUSEMOTION,
            pygame.MOUSEWHEEL,
            pygame.KEYDOWN,
            pygame.TEXTINPUT,
        ):
            return True
        return False

    def draw(self) -> None:
        if not self.visible:
            return
        if self._overlay_surface.get_size() != self.screen.get_size():
            self._overlay_surface = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            self._overlay_surface.fill((0, 0, 0, self.overlay_alpha))
        self.screen.blit(self._overlay_surface, (0, 0))
        super().draw()
        y_cursor = self.rect.y + self.header_height + 20
        for surf in self._msg_surfaces:
            tx = self.rect.centerx - surf.get_width() // 2
            self.screen.blit(surf, (tx, y_cursor))
            y_cursor += surf.get_height() + 4


DialogBox = Modal
