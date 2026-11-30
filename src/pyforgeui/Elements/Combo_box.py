import pygame
from ..Behavior.Mouse_collision import MouseCollision
from ..VisualFX import RetroVisualFX
from .._utils import compute_dt, invoke_callback, normalize_color, validate_config_keys
from .Text_button import TextButton, _TEXT_BUTTON_KEYS

_COMBO_KEYS = _TEXT_BUTTON_KEYS | frozenset({
    "type_dropdown",
    "size",
    "max_dropdown_height",
    "max_dropdown_width",
    "hover_dropdown",
    "replace_text",
    "close_on_select",
    "adapt_dropdown",
    "draw_scroll",
    "command_dropdown",
    "padding_x",
    "padding_y",
    "item_spacing",
    "on_change",
})


class ComboBox(TextButton):
    def __init__(self, config: dict) -> None:
        if type(self) in (ComboBox, ComboBoxDown, ComboBoxUp, ComboBoxRight, ComboBoxLeft):
            validate_config_keys(type(self).__name__, config, _COMBO_KEYS)
        self._is_dropdown_open: bool = False
        self._last_draw_tick: int = 0
        self._last_toggle_tick: int = -1000
        self._anim_last_tick: int | None = None
        self._owner_popup = self
        super().__init__(config)
        from ..Elements_Factory import ElementsFactory
        self.type_dropdown: str = self.get_icon()
        raw_size = config.get("size", None)
        if raw_size is not None:
            self._requested_size: tuple[int, int] | None = (int(raw_size[0]), int(raw_size[1]))
            self.dropdown: list[int] = [int(raw_size[0]), int(raw_size[1])]
        else:
            self._requested_size = None
            self.dropdown = [self.font.size(self.text)[0] + self.font.size(self.type_dropdown)[0], 100]

        self.max_dropdown_height: int | None = config.get("max_dropdown_height", None)
        self.max_dropdown_width: int | None = config.get("max_dropdown_width", None)
        self.hover_dropdown: tuple[int, int, int] = normalize_color(config.get("hover_dropdown", (56, 189, 248)))
        self.replace_text: bool = config.get("replace_text", False)
        self.close_on_select: bool = config.get("close_on_select", True)
        self.adapt_dropdown: bool = config.get("adapt_dropdown", True)
        self.draw_scroll: bool = config.get("draw_scroll", True)
        self.command_dropdown = config.get("command_dropdown", None)
        self.on_change = config.get("on_change", None)
        self.anim_height_dropdown: int = 0
        self.options: list[str] = []
        self.option_buttons: dict = {}
        self._last_layout_rect: pygame.Rect | None = None
        self.padding_x: int = config.get("padding_x", 8)
        self.padding_y: int = config.get("padding_y", 6)
        self.item_spacing: int = config.get("item_spacing", 6)

        self.factory = ElementsFactory({
            "screen": self.screen,
            "window": self.window,
            "font": self.font,
            "color": self.color,
            "hover_color": self.hover_color,
            "sound_hover": self.sound_hover,
            "sound_touch": self.sound_touch,
            "modern_style": self.modern_style,
        })
        self.button_dropdown = self.factory.create_TextButton({
            "position": (int(self.position[0]) + self.font.size(self.text)[0], int(self.position[1])),
            "text": self.type_dropdown,
            "hover_bg": False,
            "command1": self.toggle_dropdown,
            "command2": self.command_dropdown if callable(self.command_dropdown) else None,
        })
        self.button_dropdown._owner_popup = self
        if not any(callable(c) for c in self.commands):
            self.commands = [self.toggle_dropdown]
            if callable(self.command_dropdown):
                self.commands.append(self.command_dropdown)
        self._update_combo_hover_surface()
        self.rect: dict[str, object] = {
            "button": pygame.Rect(int(self.position[0]), int(self.position[1]), *self.font.size(self.text)),
            "dropdown": self.button_dropdown,
        }

    def _update_combo_hover_surface(self) -> None:
        if getattr(self, "modern_style", True) and hasattr(self, "type_dropdown"):
            self._combo_hover_surface, self._combo_hover_pad, _, _ = RetroVisualFX.render_text_styled(
                self.font,
                f"{self.text}{self.type_dropdown}",
                self.hover_color,
                shadow=True,
                glow=True,
                glow_color=self.hover_color,
                glow_radius=4,
            )
        elif hasattr(self, "type_dropdown"):
            self._combo_hover_surface = self.font.render(f"{self.text}{self.type_dropdown}", True, self.hover_color)
            self._combo_hover_pad = (0, 0)

    @property
    def is_dropdown_open(self) -> bool:
        return self._is_dropdown_open

    @is_dropdown_open.setter
    def is_dropdown_open(self, value: bool) -> None:
        if value and not self._is_effectively_enabled():
            return
        val = bool(value)
        self._is_dropdown_open = val
        if val:
            try:
                self._last_draw_tick = pygame.time.get_ticks()
            except pygame.error:
                self._last_draw_tick = 0
            MouseCollision.set_active_popup(self)
        else:
            MouseCollision.clear_active_popup(self)

    def toggle_dropdown(self) -> None:
        if not self._is_effectively_enabled():
            return
        try:
            now = pygame.time.get_ticks()
        except pygame.error:
            now = 0
        if (now - self._last_toggle_tick) < 40:
            return
        self._last_toggle_tick = now
        if self._is_dropdown_open:
            self.close_dropdown(block_click=True)
        else:
            self.is_dropdown_open = True
            MouseCollision._popup_block_until_release = True
            MouseCollision._popup_closed_tick = now

    def close_dropdown(self, block_click: bool = True) -> None:
        self._is_dropdown_open = False
        self.anim_height_dropdown = 0
        if hasattr(self, "button_dropdown"):
            self.button_dropdown.change_item({"color": self.color})
        for btn in self.option_buttons.values():
            btn.states["active"] = False
            btn.states["is_hovered"] = False
        MouseCollision.clear_active_popup(self, block_click=block_click)

    def get_header_rect(self) -> pygame.Rect:
        btn_rect = self.rect["button"] if isinstance(self.rect, dict) and "button" in self.rect else pygame.Rect(int(self.position[0]), int(self.position[1]), 0, 0)
        if hasattr(self, "button_dropdown") and isinstance(self.button_dropdown.rect, pygame.Rect):
            return btn_rect.union(self.button_dropdown.rect)
        return btn_rect.copy()

    def get_dropdown_overlay_rect(self) -> pygame.Rect:
        if self.adapt_dropdown and self.option_buttons:
            self._adapt_size_dropdown()
        base = self._get_target_dropdown_rect()
        if hasattr(self, "scroll") and self._needs_scroll_for_target(base) and isinstance(self.scroll.rect, dict) and "rect" in self.scroll.rect:
            return base.union(self.scroll.rect["rect"])
        return base

    def get_total_interactive_rect(self) -> pygame.Rect:
        header = self.get_header_rect()
        if self._is_dropdown_open:
            return header.union(self.get_dropdown_overlay_rect())
        return header

    def get_bounding_rect(self) -> pygame.Rect:
        return self.get_header_rect()

    def _get_target_dropdown_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position[0]), int(self.position[1] + self.font.get_height()), int(self.dropdown[0]), int(self.dropdown[1]))

    def _update_surfaces(self) -> None:
        prev_rect = getattr(self, "rect", None)
        super()._update_surfaces()
        self._update_combo_hover_surface()
        bw, bh = self.font.size(self.text)
        btn_rect = pygame.Rect(int(self.position[0]), int(self.position[1]), bw, bh)
        if isinstance(prev_rect, dict):
            prev_rect["button"] = btn_rect
            self.rect = prev_rect
        else:
            self.rect = btn_rect
        if hasattr(self, "button_dropdown"):
            self.button_dropdown.set_position(int(self.position[0]) + bw, int(self.position[1]))

    def move(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        self.position = (self.position[0] + dx, self.position[1] + dy)
        if isinstance(self.rect, dict) and "button" in self.rect:
            self.rect["button"].move_ip(dx, dy)
        self.button_dropdown.move(dx, dy)
        for btn in self.option_buttons.values():
            btn.move(dx, dy)
        if hasattr(self, "scroll"):
            self.scroll.move(dx, dy)
        if hasattr(self, "dropdown_rect") and isinstance(self.dropdown_rect, pygame.Rect):
            self.dropdown_rect.move_ip(dx, dy)

    def change_item(self, config: dict) -> None:
        if "position" in config:
            pos = config["position"]
            nx, ny = int(pos[0]), int(pos[1])
            self.move(nx - int(self.position[0]), ny - int(self.position[1]))
            cfg_no_pos = {k: v for k, v in config.items() if k != "position"}
        else:
            cfg_no_pos = config
        if cfg_no_pos:
            super().change_item(cfg_no_pos)

    def get_icon(self) -> str:
        raise NotImplementedError

    def is_vertical(self) -> bool:
        return False

    def _get_rect_dropdown(self) -> pygame.Rect:
        raise NotImplementedError

    def _adapt_size_dropdown(self) -> None:
        raise NotImplementedError

    def _check_buttons_position(self, i: int, text: str = "", first: bool = False) -> tuple[int, int]:
        raise NotImplementedError

    def _update_scroll_before_draw(self) -> None:
        pass

    def _post_repeat_charge(self, i: int, text: str, button: object) -> None:
        pass

    def _create_scroll(self) -> None:
        if self.is_vertical():
            self.scroll = self.factory.create_ScrollBar({
                "position": (int(self.position[0]) + self.dropdown[0], int(self.position[1]) + self.font.get_height(), 20, self.dropdown[1]),
                "type_of_orientation": "vertical",
                "thumb_height": max(18, min(32, self.dropdown[1] // 3)),
                "color_bar": (56, 189, 248),
                "modern_style": self.modern_style,
            })
        else:
            self.scroll = self.factory.create_ScrollBar({
                "position": (
                    int(self.position[0]) + (self.font.size(self.text)[0] + self.font.size(self.type_dropdown)[0]),
                    int(self.position[1] + (self.font.get_height() / 2) + self.dropdown[1]),
                    self.dropdown[0],
                    20,
                ),
                "type_of_orientation": "horizontal",
                "thumb_width": max(18, min(32, self.dropdown[0] // 3)),
                "color_bar": (56, 189, 248),
                "modern_style": self.modern_style,
            })

        self.scroll._owner_popup = self
        self.scroll._managed_by_events = True

    def _ensure_popup_layout(self) -> None:
        if self.adapt_dropdown and self.option_buttons:
            self._adapt_size_dropdown()
        if not hasattr(self, "dropdown_rect") or not isinstance(self.dropdown_rect, pygame.Rect):
            self.dropdown_rect = self._get_target_dropdown_rect()
        if self.draw_scroll and self.option_buttons:
            self._rebuild_scroll()

    def handle_popup_event(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_dropdown_open or not self._is_effectively_enabled():
            return False

        self._ensure_popup_layout()
        target_rect = self._get_target_dropdown_rect()
        pos = self.get_event_pos(event)

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close_dropdown(block_click=False)
            return True

        if hasattr(self, "scroll") and self._needs_scroll_for_target(target_rect):
            self.scroll._coord_scale = self._coord_scale
            if self.scroll.events(event):
                return True

        vis = self._visible_buttons()
        for button in vis:
            button._coord_scale = self._coord_scale
            button._managed_by_events = True
            in_target = target_rect.colliderect(button.rect) and target_rect.collidepoint(pos)
            is_active = bool(button.states.get("active", False))
            if event.type == pygame.MOUSEBUTTONDOWN and not in_target:
                continue
            if event.type in (pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION) and not (in_target or is_active):
                continue
            if button.events(event):
                return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.get_header_rect().collidepoint(pos):
                self.close_dropdown(block_click=True)
                return True
            if self.get_dropdown_overlay_rect().collidepoint(pos):
                return True
            self.close_dropdown(block_click=True)
            return True

        if event.type in (pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
            if self.get_total_interactive_rect().collidepoint(pos):
                return True

        return False

    def events(self, event: pygame.event.Event) -> bool:
        self._managed_by_events = True
        if not self._is_effectively_enabled():
            if self._is_dropdown_open:
                self.close_dropdown(block_click=False)
            return False
        if self._is_dropdown_open:
            return self.handle_popup_event(event)
        return self.handle_button_event(event, hit_fn=lambda p: self.get_header_rect().collidepoint(p))

    def activate(self) -> None:
        if self._is_effectively_enabled():
            self.toggle_dropdown()

    def cancel_interaction(self) -> None:
        super().cancel_interaction()
        if self._is_dropdown_open:
            self.close_dropdown(block_click=False)

    def draw_dropdown_overlay(self) -> None:
        if not self.visible or not self._is_dropdown_open:
            return
        self.draw_rect_dropdown()

    def draw(self) -> None:
        if not getattr(self, "visible", True):
            if self._is_dropdown_open:
                self.close_dropdown(block_click=False)
            self.states["is_hovered"] = False
            self.states["active"] = False
            return

        header_rect = self.get_header_rect()
        if self._is_visual_occluded_by_popup(header_rect):
            self.states["is_hovered"] = False
            self.states["active"] = False
            return

        self.button_dropdown.enabled = self._is_effectively_enabled()
        self.button_dropdown._ui_suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        self.button_dropdown._managed_by_events = self._managed_by_events
        self.button_dropdown._coord_scale = self._coord_scale

        mouse_pos = self.get_mouse_pos()
        suppress_hover = bool(getattr(self, "_ui_suppress_hover", False))
        eff_enabled = self._is_effectively_enabled()
        is_header_hovered = (
            eff_enabled
            and not suppress_hover
            and self.detect_mouse
            and not self._is_occluded_by_popup(header_rect, mouse_pos)
            and header_rect.collidepoint(mouse_pos)
        )
        if getattr(self, "modern_style", True) and (is_header_hovered or self.is_dropdown_open):
            RetroVisualFX.draw_hover_pill(
                self.screen,
                header_rect,
                progress=1.0 if is_header_hovered else 0.7,
                hover_color=self.hover_color,
                accent_color=self.hover_dropdown,
                compact=True,
                is_selected=self.is_dropdown_open,
            )

        self._blit_normal()
        self.button_dropdown.draw()

        if self.is_dropdown_open:
            try:
                self._last_draw_tick = pygame.time.get_ticks()
            except pygame.error:
                pass
            if MouseCollision._active_popup is not self:
                MouseCollision.set_active_popup(self)
            if not self._managed_by_events:
                pressed_mouse = pygame.mouse.get_pressed()
                if (
                    pressed_mouse[0]
                    and not MouseCollision._popup_block_until_release
                    and not self.get_total_interactive_rect().collidepoint(mouse_pos)
                ):
                    self.close_dropdown(block_click=False)
                elif not MouseCollision._deferred_popup_overlay:
                    self.draw_rect_dropdown()
            elif not MouseCollision._deferred_popup_overlay:
                self.draw_rect_dropdown()
        else:
            self.anim_height_dropdown = 0
            self.button_dropdown.change_item({"color": (56, 189, 248) if getattr(self, "modern_style", True) else self.color})

        if self.detect_mouse:
            self.mouse_collision(self.rect["button"], mouse_pos, self.draw_hover_effect)
        if self.pressed and not self._managed_by_events:
            self._draw_fallback_poll(self.rect["button"], mouse_pos, hit_fn=lambda p: self.get_header_rect().collidepoint(p))

    def draw_hover_effect(self) -> pygame.Rect:
        hx, hy = getattr(self, "_combo_hover_pad", (0, 0))
        return self.screen.blit(self._combo_hover_surface, (int(self.position[0]) - hx, int(self.position[1]) - hy))

    def _visible_buttons(self) -> list:
        if self.replace_text:
            return [btn for btn in self.option_buttons.values() if btn.text != self.text]
        return list(self.option_buttons.values())

    def draw_rect_dropdown(self) -> None:
        self.button_dropdown.change_item({"color": self.hover_color if getattr(self, "modern_style", True) else self.hover_dropdown})
        if self.adapt_dropdown and self.option_buttons:
            self._adapt_size_dropdown()
        self.dropdown_rect = self._get_rect_dropdown()

        if getattr(self, "modern_style", True):
            RetroVisualFX.draw_hud_frame(
                self.screen,
                self.dropdown_rect,
                accent_color=self.hover_dropdown,
                bg_color=(10, 16, 34),
                bg_alpha=244,
                border_radius=6,
                corner_size=8,
                glow=True,
            )
        else:
            pygame.draw.rect(self.screen, self.hover_dropdown, self.dropdown_rect)
            pygame.draw.rect(self.screen, self.color, self.dropdown_rect, 2)

        if self.draw_scroll and self.option_buttons:
            self._rebuild_scroll()

        vis = self._visible_buttons()
        prev_clip = self.screen.get_clip()
        self.screen.set_clip(self.dropdown_rect)
        try:
            for idx, button in enumerate(vis):
                button._managed_by_events = self._managed_by_events
                button._coord_scale = self._coord_scale
                self._draw_option_buttons(button)
                if getattr(self, "modern_style", True) and self.is_vertical() and idx < len(vis) - 1 and self._is_button_visible(button):
                    sep_y = button.rect.bottom + self.item_spacing // 2
                    if self.dropdown_rect.top + 4 < sep_y < self.dropdown_rect.bottom - 4:
                        pygame.draw.line(
                            self.screen,
                            (40, 68, 110),
                            (self.dropdown_rect.left + 6, sep_y),
                            (self.dropdown_rect.right - 6, sep_y),
                            1,
                        )
        finally:
            self.screen.set_clip(prev_clip)

        if hasattr(self, "scroll") and self._needs_scroll():
            self.scroll._managed_by_events = self._managed_by_events
            self.scroll._coord_scale = self._coord_scale
            self._draw_scroll()

    def _needs_scroll_for_target(self, target_rect: pygame.Rect) -> bool:
        vis = self._visible_buttons()
        if not vis:
            return False
        if self.is_vertical():
            if any(b.rect.bottom > target_rect.bottom or b.rect.top < target_rect.top for b in vis):
                return True
        else:
            if any(b.rect.right > target_rect.right or b.rect.left < target_rect.left for b in vis):
                return True
        return False

    def _needs_scroll(self) -> bool:
        vis = self._visible_buttons()
        if not vis or not hasattr(self, "dropdown_rect"):
            return False
        if not all(self._is_button_visible(b) for b in vis):
            return True
        if hasattr(self, "scroll"):
            if self.is_vertical() and self.scroll.thumb_rect.y > self.scroll.rect["rect"].y:
                return True
            if not self.is_vertical() and self.scroll.thumb_rect.x > self.scroll.rect["rect"].x:
                return True
        return False

    def _draw_option_buttons(self, button: object) -> None:
        if self._is_button_visible(button):
            button.draw()

    def _is_button_visible(self, button: object) -> bool:
        if self.is_vertical():
            return button.rect.bottom <= self.dropdown_rect.bottom and button.rect.top >= self.dropdown_rect.top
        return button.rect.right <= self.dropdown_rect.right and button.rect.left >= self.dropdown_rect.left

    def _draw_scroll(self) -> None:
        self._update_scroll_before_draw()
        self.scroll.draw()

    def _rebuild_scroll(self) -> None:
        self._create_scroll()
        self.scroll.scroll_area = self._get_target_dropdown_rect()
        self.rect["scroll"] = self.scroll.rect
        self.scroll.update_elements(self._visible_buttons())
        self.draw_scroll = False

    def _on_option_clicked(self, option_key: str) -> None:
        if self.replace_text:
            self._select_option_by_key(option_key)
        else:
            if callable(self.on_change):
                invoke_callback(self.on_change, option_key)
            if self.close_on_select:
                self.close_dropdown(block_click=True)

    def clear_elements(self) -> None:
        """Removes all loaded options from the ComboBox."""
        for k in [k for k in self.rect if str(k).startswith(("elements_", "buttons_"))]:
            del self.rect[k]
        self.options.clear()
        self.option_buttons.clear()
        self._last_layout_rect = None
        if hasattr(self, "scroll"):
            self.scroll.elements = []
            self.scroll.initial_positions = []
            self.scroll._base_positions = {}
            self.scroll.content_size = 0
        self.adapt_dropdown = True
        self.draw_scroll = True

    def clear(self) -> None:
        self.clear_elements()

    def get_value(self) -> str:
        return self.text

    def set_value(self, value: str, trigger_callback: bool = True) -> None:
        val = str(value)
        if val == self.text:
            return
        self.text = val
        self._update_surfaces()
        if self.replace_text and self.option_buttons:
            self.charge_buttons([b for b in self.option_buttons.values() if b.text != self.text], True)
            self.adapt_dropdown = True
            self._adapt_size_dropdown()
            self._rebuild_scroll()
        if trigger_callback and callable(self.on_change):
            invoke_callback(self.on_change, self.text)

    def charge_elements(self, options: dict, clear: bool = True) -> None:
        if clear:
            self.clear_elements()
        self._last_layout_rect = None
        start_idx = len(self.options)
        for i, (option, action) in enumerate(options.items()):
            opt_str = str(option)
            pos = self._check_buttons_position(start_idx + i, opt_str, first=(start_idx == 0 and i == 0))
            button = self.factory.create_TextButton({
                "text": opt_str,
                "position": pos,
                "command1": lambda opt=opt_str: self._on_option_clicked(opt),
                "command2": action if callable(action) else None,
            })
            button._owner_popup = self
            button._managed_by_events = self._managed_by_events
            self._last_layout_rect = button.rect
            self._repeat_charge(f"elements_{start_idx + i}", opt_str, button, start_idx + i)
        if self.replace_text and self.text in self.option_buttons:
            self.charge_buttons([btn for btn in self.option_buttons.values() if btn.text != self.text], True)
        self.adapt_dropdown = True
        self.draw_scroll = True

    def charge_buttons(self, buttons: list, first: bool = False) -> None:
        self._last_layout_rect = None
        for i, button in enumerate(buttons):
            button._owner_popup = self
            button._managed_by_events = self._managed_by_events
            is_first = first if i == 0 else False
            button.position = self._check_buttons_position(i, button.text, is_first)
            if hasattr(button, "rect"):
                if isinstance(button.rect, pygame.Rect):
                    button.rect.topleft = button.position
                    self._last_layout_rect = button.rect
                elif isinstance(button.rect, dict) and "button" in button.rect:
                    button.rect["button"].topleft = button.position
                    self._last_layout_rect = button.rect["button"]
            self._repeat_charge(f"buttons_{i}", button.text, button, i)

    def _repeat_charge(self, key, text, button, i) -> None:
        button._owner_popup = self
        self.option_buttons[text] = button
        self.rect[key] = button
        if text not in self.options:
            self.options.append(text)
        self._post_repeat_charge(i, text, button)

    def _select_option_by_key(self, option_key: str) -> None:
        if option_key in self.option_buttons:
            self.text = option_key
            self._update_surfaces()
            self.option_buttons[option_key].position = self.position
            self.option_buttons[option_key].rect = pygame.Rect(int(self.position[0]), int(self.position[1]), *self.font.size(self.text))
            self.close_dropdown(block_click=True)
            if callable(self.on_change):
                invoke_callback(self.on_change, self.text)
        self.charge_buttons([button for button in self.option_buttons.values() if button.text != self.text], True)
        self.adapt_dropdown = True
        self._adapt_size_dropdown()
        self._rebuild_scroll()

    def _select_option(self, index: int) -> None:
        if 0 <= index < len(self.options):
            self._select_option_by_key(self.options[index])

    def return_buttons(self, button: str):
        return self.option_buttons[button]


class ComboBoxDown(ComboBox):
    def get_icon(self) -> str:
        return " V"

    def is_vertical(self) -> bool:
        return True

    def _get_rect_dropdown(self) -> pygame.Rect:
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        if self.anim_height_dropdown < self.dropdown[1]:
            step = max(1, int(self.dropdown[1] * dt * 6.0))
            self.anim_height_dropdown = min(self.dropdown[1], self.anim_height_dropdown + step)
        else:
            self.anim_height_dropdown = self.dropdown[1]
        return pygame.Rect(int(self.position[0]), int(self.position[1]) + self.font.get_height(), int(self.dropdown[0]), int(self.anim_height_dropdown))

    def _adapt_size_dropdown(self) -> None:
        vis = self._visible_buttons()
        count = max(1, len(vis))
        row_h = self.font.get_height() + self.padding_y * 2
        natural_h = self.padding_y * 2 + count * self.font.get_height() + max(0, count - 1) * self.item_spacing
        scr_w, scr_h = self.screen.get_size()
        avail_h = max(row_h, scr_h - int(self.position[1] + self.font.get_height()) - 8)
        cap_h = avail_h
        if self.max_dropdown_height is not None:
            cap_h = min(cap_h, max(row_h, int(self.max_dropdown_height)))
        elif self._requested_size is not None:
            cap_h = min(cap_h, max(row_h, self._requested_size[1]))
        self.dropdown[1] = min(natural_h, cap_h)

        if vis:
            max_w = max(self.font.size(b.text)[0] for b in vis)
            natural_w = max(self.dropdown[0], max_w + self.padding_x * 2)
            avail_w = max(40, scr_w - int(self.position[0]) - 28)
            if self.max_dropdown_width is not None:
                natural_w = min(natural_w, int(self.max_dropdown_width))
            self.dropdown[0] = min(natural_w, avail_w)
        self.adapt_dropdown = False

    def _check_buttons_position(self, i: int, text: str = "", first: bool = False) -> tuple[int, int]:
        x = int(self.position[0] + self.padding_x)
        if self._last_layout_rect is None or first:
            y = int(self.position[1] + self.font.get_height() + self.padding_y)
        else:
            y = int(self._last_layout_rect.bottom + self.item_spacing)
        return (x, y)

    def _update_scroll_before_draw(self) -> None:
        self.scroll.rect["rect"].height = self.dropdown_rect.height

    def _post_repeat_charge(self, i: int, text: str, button: object) -> None:
        self.dropdown[0] = max(self.dropdown[0], self.font.size(button.text)[0] + self.padding_x * 2)


class ComboBoxUp(ComboBox):
    def get_icon(self) -> str:
        return " ^"

    def is_vertical(self) -> bool:
        return True

    def _get_target_dropdown_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position[0]), int(self.position[1] - self.dropdown[1]), int(self.dropdown[0]), int(self.dropdown[1]))

    def _get_rect_dropdown(self) -> pygame.Rect:
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        if self.anim_height_dropdown < self.dropdown[1]:
            step = max(1, int(self.dropdown[1] * dt * 6.0))
            self.anim_height_dropdown = min(self.dropdown[1], self.anim_height_dropdown + step)
        else:
            self.anim_height_dropdown = self.dropdown[1]
        return pygame.Rect(int(self.position[0]), int(self.position[1]) - int(self.anim_height_dropdown), int(self.dropdown[0]), int(self.anim_height_dropdown))

    def _adapt_size_dropdown(self) -> None:
        vis = self._visible_buttons()
        count = max(1, len(vis))
        row_h = self.font.get_height() + self.padding_y * 2
        natural_h = self.padding_y * 2 + count * self.font.get_height() + max(0, count - 1) * self.item_spacing
        scr_w, _ = self.screen.get_size()
        avail_h = max(row_h, int(self.position[1]) - 8)
        cap_h = avail_h
        if self.max_dropdown_height is not None:
            cap_h = min(cap_h, max(row_h, int(self.max_dropdown_height)))
        elif self._requested_size is not None:
            cap_h = min(cap_h, max(row_h, self._requested_size[1]))
        self.dropdown[1] = min(natural_h, cap_h)

        if vis:
            max_w = max(self.font.size(b.text)[0] for b in vis)
            natural_w = max(self.dropdown[0], max_w + self.padding_x * 2)
            avail_w = max(40, scr_w - int(self.position[0]) - 28)
            if self.max_dropdown_width is not None:
                natural_w = min(natural_w, int(self.max_dropdown_width))
            self.dropdown[0] = min(natural_w, avail_w)
        self.adapt_dropdown = False

    def _check_buttons_position(self, i: int, text: str = "", first: bool = False) -> tuple[int, int]:
        x = int(self.position[0] + self.padding_x)
        if self._last_layout_rect is None or first:
            y = int(self.position[1] - self.font.get_height() - self.padding_y)
        else:
            y = int(self._last_layout_rect.top - self.font.get_height() - self.item_spacing)
        return (x, y)

    def _update_scroll_before_draw(self) -> None:
        if self.dropdown_rect.height != self.dropdown[1]:
            self.scroll.rect["rect"].y = self.scroll.rect["thumb"].y = self.dropdown_rect.y
        self.scroll.rect["rect"].height = self.dropdown_rect.height

    def _post_repeat_charge(self, i: int, text: str, button: object) -> None:
        self.dropdown[0] = max(self.dropdown[0], self.font.size(button.text)[0] + self.padding_x * 2)


class ComboBoxRight(ComboBox):
    def get_icon(self) -> str:
        return " >"

    def _dropdown_start_x(self) -> int:
        return int(self.position[0] + self.font.size(self.text)[0] + self.font.size(self.type_dropdown)[0] + 4)

    def _dropdown_top_y(self) -> int:
        return int(self.position[1] - self.padding_y // 2)

    def _get_target_dropdown_rect(self) -> pygame.Rect:
        return pygame.Rect(self._dropdown_start_x(), self._dropdown_top_y(), int(self.dropdown[0]), int(self.dropdown[1]))

    def _get_rect_dropdown(self) -> pygame.Rect:
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        if self.anim_height_dropdown < self.dropdown[0]:
            step = max(1, int(self.dropdown[0] * dt * 6.0))
            self.anim_height_dropdown = min(self.dropdown[0], self.anim_height_dropdown + step)
        else:
            self.anim_height_dropdown = self.dropdown[0]
        return pygame.Rect(self._dropdown_start_x(), self._dropdown_top_y(), int(self.anim_height_dropdown), int(self.dropdown[1]))

    def _adapt_size_dropdown(self) -> None:
        vis = self._visible_buttons()
        scr_w, _ = self.screen.get_size()
        if vis:
            left_bound = min(b.rect.left for b in vis)
            right_bound = max(b.rect.right for b in vis)
            natural_w = (right_bound - left_bound) + self.padding_x * 2
            avail_w = max(60, scr_w - self._dropdown_start_x() - 8)
            cap_w = avail_w
            if self.max_dropdown_width is not None:
                cap_w = min(cap_w, int(self.max_dropdown_width))
            elif self._requested_size is not None:
                cap_w = min(cap_w, max(60, self._requested_size[0]))
            self.dropdown[0] = min(natural_w, cap_w)
        self.dropdown[1] = self.font.get_height() + self.padding_y * 2
        self.adapt_dropdown = False

    def _check_buttons_position(self, i: int, text: str = "", first: bool = False) -> tuple[int, int]:
        y = int(self._dropdown_top_y() + self.padding_y)
        if self._last_layout_rect is None or first:
            x = int(self._dropdown_start_x() + self.padding_x)
        else:
            x = int(self._last_layout_rect.right + self.item_spacing * 2)
        return (x, y)

    def _update_scroll_before_draw(self) -> None:
        self.scroll.rect["rect"].x = self.dropdown_rect.x
        self.scroll.rect["rect"].y = self.dropdown_rect.bottom
        self.scroll.rect["thumb"].y = self.dropdown_rect.bottom
        self.scroll.rect["rect"].width = self.dropdown_rect.width
        self.scroll.rect["thumb"].x = max(
            self.scroll.rect["rect"].left,
            min(self.scroll.rect["thumb"].x, self.scroll.rect["rect"].right - self.scroll.thumb_size),
        )


class ComboBoxLeft(ComboBox):
    def get_icon(self) -> str:
        return " <"

    def _dropdown_top_y(self) -> int:
        return int(self.position[1] - self.padding_y // 2)

    def _get_target_dropdown_rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position[0] - self.dropdown[0] - 4), self._dropdown_top_y(), int(self.dropdown[0]), int(self.dropdown[1]))

    def _get_rect_dropdown(self) -> pygame.Rect:
        dt, self._anim_last_tick = compute_dt(self._anim_last_tick)
        if self.anim_height_dropdown < self.dropdown[0]:
            step = max(1, int(self.dropdown[0] * dt * 6.0))
            self.anim_height_dropdown = min(self.dropdown[0], self.anim_height_dropdown + step)
        else:
            self.anim_height_dropdown = self.dropdown[0]
        return pygame.Rect(int(self.position[0]) - int(self.anim_height_dropdown) - 4, self._dropdown_top_y(), int(self.anim_height_dropdown), int(self.dropdown[1]))

    def _adapt_size_dropdown(self) -> None:
        vis = self._visible_buttons()
        if vis:
            left_bound = min(b.rect.left for b in vis)
            right_bound = max(b.rect.right for b in vis)
            natural_w = (right_bound - left_bound) + self.padding_x * 2
            avail_w = max(60, int(self.position[0]) - 12)
            cap_w = avail_w
            if self.max_dropdown_width is not None:
                cap_w = min(cap_w, int(self.max_dropdown_width))
            elif self._requested_size is not None:
                cap_w = min(cap_w, max(60, self._requested_size[0]))
            self.dropdown[0] = min(natural_w, cap_w)
        self.dropdown[1] = self.font.get_height() + self.padding_y * 2
        self.adapt_dropdown = False

    def _check_buttons_position(self, i: int, text: str = "", first: bool = False) -> tuple[int, int]:
        y = int(self._dropdown_top_y() + self.padding_y)
        if self._last_layout_rect is None or first:
            x = int(self.position[0] - self.font.size(text)[0] - self.padding_x - 4)
        else:
            x = int(self._last_layout_rect.left - self.font.size(text)[0] - self.item_spacing * 2)
        return (x, y)

    def _update_scroll_before_draw(self) -> None:
        self.scroll.rect["rect"].y = self.dropdown_rect.bottom
        self.scroll.rect["thumb"].y = self.dropdown_rect.bottom
        if self.dropdown_rect.width != self.dropdown[0]:
            self.scroll.rect["rect"].x = self.scroll.rect["thumb"].x = self.dropdown_rect.x
        else:
            self.scroll.rect["rect"].x = self.dropdown_rect.x
        self.scroll.rect["rect"].width = self.dropdown_rect.width
