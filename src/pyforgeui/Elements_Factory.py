from .Elements import (
    Text,
    TextButton,
    PolygonButton,
    InputText,
    ScrollBar,
    ComboBox,
    ComboBoxDown,
    ComboBoxUp,
    ComboBoxRight,
    ComboBoxLeft,
    CheckBox,
    ToggleSwitch,
    Slider,
    ProgressBar,
    Image,
    ImageButton,
    RadioButton,
    RadioGroup,
    NumberSpinner,
    KeybindButton,
    Tooltip,
)
from .Containers import Panel, StackLayout, GridLayout, Modal, DialogBox, TabContainer
from .UI_Manager import UIManager
from .VisualFX import RetroBackdrop
from .Theme import Theme, resolve_theme_for
from ._utils import get_default_font


class ElementsFactory:
    """Centralized factory for creating themed PyForgeUI widgets, containers, and retro-modern visual effects."""

    def __init__(self, config: dict) -> None:
        self.screen = config["screen"]
        self.window = config.get("window", None)
        self.theme: Theme | dict | None = config.get("theme", None)
        self.font = config.get("font") or get_default_font(25)

        wildcard = resolve_theme_for(self.theme, "*")
        self.color = config.get("color", wildcard.get("color", (255, 255, 255)))
        self.hover_color = config.get("hover_color", wildcard.get("hover_color", (255, 199, 51)))
        self.color_back = config.get("color_back", wildcard.get("color_back", (255, 255, 255)))
        self.sound_hover = config.get("sound_hover", None)
        self.sound_touch = config.get("sound_touch", None)
        self.modern_style = config.get("modern_style", wildcard.get("modern_style", True))

    def set_theme(self, theme: Theme | dict | None) -> None:
        """Updates the active factory theme (Theme preset or dictionary) for subsequent widget creations."""
        self.theme = theme
        wildcard = resolve_theme_for(self.theme, "*")
        if "color" in wildcard:
            self.color = wildcard["color"]
        if "hover_color" in wildcard:
            self.hover_color = wildcard["hover_color"]
        if "color_back" in wildcard:
            self.color_back = wildcard["color_back"]
        if "modern_style" in wildcard:
            self.modern_style = wildcard["modern_style"]

    def _base_config(
        self,
        config: dict,
        widget_name: str,
        include_font: bool = True,
        include_sounds: bool = True,
    ) -> dict:
        base: dict = {
            "screen": self.screen,
            "window": self.window,
            "color": self.color,
            "hover_color": self.hover_color,
            "modern_style": self.modern_style,
        }
        if include_font:
            base["font"] = self.font
        if include_sounds:
            base["sound_hover"] = self.sound_hover
            base["sound_touch"] = self.sound_touch
        theme_overrides = resolve_theme_for(self.theme, widget_name)
        base.update(theme_overrides)
        base.update(config)
        return base

    def create_Text(self, config: dict) -> Text:
        return Text(self._base_config(config, "Text", include_font=True, include_sounds=False))

    def create_TextButton(self, config: dict) -> TextButton:
        return TextButton(self._base_config(config, "TextButton"))

    def create_PolygonButton(self, config: dict) -> PolygonButton:
        return PolygonButton(self._base_config(config, "PolygonButton", include_font=False))

    def create_InputText(self, config: dict) -> InputText:
        base = self._base_config(config, "InputText")
        if "color_back" not in config and "color_back" not in resolve_theme_for(self.theme, "InputText"):
            base["color_back"] = self.color_back
        return InputText(base)

    def create_ScrollBar(self, config: dict) -> ScrollBar:
        return ScrollBar(self._base_config(config, "ScrollBar", include_font=False))

    def create_ComboBox(self, config: dict) -> ComboBox:
        type_key = (config.get("type_dropdown", "down")).lower()
        mapping = {
            "down": ComboBoxDown,
            "up": ComboBoxUp,
            "right": ComboBoxRight,
            "left": ComboBoxLeft,
        }
        cls = mapping.get(type_key, ComboBoxDown)
        return cls(self._base_config(config, "ComboBox"))

    def create_CheckBox(self, config: dict) -> CheckBox:
        return CheckBox(self._base_config(config, "CheckBox"))

    def create_ToggleSwitch(self, config: dict) -> ToggleSwitch:
        return ToggleSwitch(self._base_config(config, "ToggleSwitch"))

    def create_Slider(self, config: dict) -> Slider:
        return Slider(self._base_config(config, "Slider"))

    def create_ProgressBar(self, config: dict) -> ProgressBar:
        return ProgressBar(self._base_config(config, "ProgressBar", include_sounds=False))

    def create_Image(self, config: dict) -> Image:
        return Image(self._base_config(config, "Image", include_font=False, include_sounds=False))

    def create_ImageButton(self, config: dict) -> ImageButton:
        return ImageButton(self._base_config(config, "ImageButton", include_font=False))

    def create_RadioButton(self, config: dict) -> RadioButton:
        return RadioButton(self._base_config(config, "RadioButton"))

    def create_RadioGroup(self, config: dict | None = None) -> RadioGroup:
        return RadioGroup(config)

    def create_NumberSpinner(self, config: dict) -> NumberSpinner:
        return NumberSpinner(self._base_config(config, "NumberSpinner"))

    def create_KeybindButton(self, config: dict) -> KeybindButton:
        return KeybindButton(self._base_config(config, "KeybindButton"))

    def create_Tooltip(self, config: dict) -> Tooltip:
        return Tooltip(self._base_config(config, "Tooltip", include_sounds=False))

    def create_Panel(self, config: dict) -> Panel:
        return Panel(self._base_config(config, "Panel"))

    def create_StackLayout(self, config: dict) -> StackLayout:
        return StackLayout(self._base_config(config, "StackLayout", include_font=False, include_sounds=False))

    def create_GridLayout(self, config: dict) -> GridLayout:
        return GridLayout(self._base_config(config, "GridLayout", include_font=False, include_sounds=False))

    def create_Modal(self, config: dict) -> Modal:
        return Modal(self._base_config(config, "Modal"))

    def create_DialogBox(self, config: dict) -> DialogBox:
        return DialogBox(self._base_config(config, "Modal"))

    def create_TabContainer(self, config: dict) -> TabContainer:
        return TabContainer(self._base_config(config, "TabContainer"))

    def create_UIManager(self, config: dict | None = None) -> UIManager:
        cfg = {"screen": self.screen, "window": self.window, "font": self.font, **(config or {})}
        return UIManager(cfg)

    def create_Backdrop(self, config: dict | None = None) -> RetroBackdrop:
        cfg = config or {}
        w, h = self.screen.get_size()
        return RetroBackdrop(
            width=cfg.get("width", w),
            height=cfg.get("height", h),
            accent_color=cfg.get("accent_color", (56, 189, 248)),
            secondary_color=cfg.get("secondary_color", (168, 85, 247)),
            num_particles=cfg.get("num_particles", 38),
        )
