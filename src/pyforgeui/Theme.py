from dataclasses import dataclass, field


@dataclass
class Theme:
    """Theme configuration preset or custom dictionary wrapper for ElementsFactory."""

    name: str = "retro_dark"
    color: tuple[int, int, int] = (255, 255, 255)
    hover_color: tuple[int, int, int] = (255, 199, 51)
    color_back: tuple[int, int, int] = (32, 36, 44)
    accent_color: tuple[int, int, int] = (56, 189, 248)
    secondary_color: tuple[int, int, int] = (168, 85, 247)
    border_color: tuple[int, int, int] = (110, 120, 140)
    header_color: tuple[int, int, int] = (48, 54, 66)
    fill_color: tuple[int, int, int] = (85, 170, 255)
    modern_style: bool = True
    auto_accent_glow: bool = True
    auto_dark_theme: bool = True
    font_size: int = 25
    border_radius: int = 6
    overrides: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def retro_dark(cls) -> "Theme":
        """Default retro-modern neon dark HUD theme."""
        return cls(name="retro_dark", modern_style=True)

    @classmethod
    def flat(cls) -> "Theme":
        """Clean flat dark theme without retro neon glow or hidden color triggers."""
        return cls(
            name="flat",
            color=(240, 244, 250),
            hover_color=(96, 165, 250),
            color_back=(30, 34, 42),
            accent_color=(96, 165, 250),
            secondary_color=(148, 163, 184),
            border_color=(82, 92, 110),
            header_color=(42, 47, 58),
            fill_color=(59, 130, 246),
            modern_style=False,
            auto_accent_glow=False,
            auto_dark_theme=False,
        )

    @classmethod
    def classic(cls) -> "Theme":
        """Alias for flat classic Pygame widget styling."""
        return cls.flat()

    @classmethod
    def light(cls) -> "Theme":
        """Clean flat light theme."""
        return cls(
            name="light",
            color=(24, 28, 36),
            hover_color=(37, 99, 235),
            color_back=(242, 245, 250),
            accent_color=(37, 99, 235),
            secondary_color=(100, 116, 139),
            border_color=(180, 190, 205),
            header_color=(224, 230, 240),
            fill_color=(37, 99, 235),
            modern_style=False,
            auto_accent_glow=False,
            auto_dark_theme=False,
        )

    def to_dict(self) -> dict[str, dict]:
        """Exports the theme as a dictionary compatible with ElementsFactory({'theme': ...})."""
        base = {
            "*": {
                "color": self.color,
                "hover_color": self.hover_color,
                "modern_style": self.modern_style,
            },
            "Text": {
                "auto_accent_glow": self.auto_accent_glow,
            },
            "InputText": {
                "color_back": self.color_back,
                "border_color": self.accent_color,
                "auto_dark_theme": self.auto_dark_theme,
            },
            "Panel": {
                "color_back": self.color_back,
                "header_color": self.header_color,
                "border_color": self.border_color,
                "border_radius": self.border_radius,
            },
            "Modal": {
                "color_back": self.color_back,
                "header_color": self.header_color,
                "border_color": self.border_color,
                "border_radius": self.border_radius,
            },
            "Slider": {
                "fill_color": self.fill_color,
            },
            "ProgressBar": {
                "color_back": self.color_back,
                "fill_color": self.fill_color,
                "border_color": self.border_color,
            },
            "TabContainer": {
                "color_back": self.color_back,
                "tab_color": self.header_color,
                "active_tab_color": self.fill_color,
                "border_color": self.border_color,
            },
        }
        for k, v in self.overrides.items():
            if isinstance(v, dict):
                base.setdefault(k, {}).update(v)
        return base


def resolve_theme_for(theme: "Theme | dict | None", widget_name: str) -> dict:
    """Resolves theme defaults for a given widget class name from a Theme instance or dict."""
    if theme is None:
        return {}
    theme_dict = theme.to_dict() if isinstance(theme, Theme) else (theme if isinstance(theme, dict) else {})
    merged: dict = {}
    wildcard = theme_dict.get("*")
    if isinstance(wildcard, dict):
        merged.update(wildcard)
    specific = theme_dict.get(widget_name)
    if isinstance(specific, dict):
        merged.update(specific)
    return merged
