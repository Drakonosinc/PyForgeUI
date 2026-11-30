from typing import Any, Callable, TypedDict
import pygame

ColorLike = tuple[int, int, int] | tuple[int, int, int, int] | list[int] | str | pygame.Color
PosLike = tuple[int, int] | tuple[int, int, int, int] | list[int] | pygame.Rect


class BaseWidgetConfig(TypedDict, total=False):
    id: str
    screen: pygame.Surface
    window: Any
    font: pygame.font.Font
    position: PosLike
    color: ColorLike
    hover_color: ColorLike
    modern_style: bool
    detect_mouse: bool
    visible: bool
    enabled: bool
    tooltip: str
    states: dict[str, Any]
    focusable: bool
    anchor: str
    pressed: bool
    repeat_button: bool
    repeat_interval: int
    sound_hover: Any
    sound_touch: Any
    command: Callable[..., Any]
    command1: Callable[..., Any]
    command2: Callable[..., Any]
    command3: Callable[..., Any]
    command4: Callable[..., Any]
    commands: list[Callable[..., Any]]


class TextConfig(BaseWidgetConfig, total=False):
    text: str
    shadow: bool
    glow: bool
    hover_glow: bool
    highlight_second_line: bool
    auto_accent_glow: bool


class TextButtonConfig(TextConfig, total=False):
    hover_bg: bool
    stepper_style: bool
    selected: bool


class PolygonButtonConfig(BaseWidgetConfig, total=False):
    position: list[tuple[int, int]] | tuple[tuple[int, int], ...]
    hover_position: list[tuple[int, int]] | tuple[tuple[int, int], ...]
    position2: list[tuple[int, int]] | tuple[tuple[int, int], ...]
    outline_color: ColorLike
    color2: ColorLike


class InputTextConfig(BaseWidgetConfig, total=False):
    text: str
    color_back: ColorLike
    pressed_color: ColorLike
    border_color: ColorLike
    border: int
    max_length: int
    placeholder: str
    auto_dark_theme: bool
    on_change: Callable[[str], Any]
    on_submit: Callable[[str], Any]


class ScrollBarConfig(BaseWidgetConfig, total=False):
    type_of_orientation: str
    color_bar: ColorLike
    wheel_step: int
    scroll_area: pygame.Rect | tuple[int, int, int, int]
    thumb_height: int
    thumb_width: int
    thumb_ratio: float
    on_change: Callable[[float], Any]


class ComboBoxConfig(TextButtonConfig, total=False):
    type_dropdown: str
    size: list[int] | tuple[int, int]
    max_dropdown_height: int
    max_dropdown_width: int
    hover_dropdown: ColorLike
    replace_text: bool
    close_on_select: bool
    adapt_dropdown: bool
    draw_scroll: bool
    command_dropdown: Callable[..., Any]
    padding_x: int
    padding_y: int
    item_spacing: int
    on_change: Callable[[str], Any]


class CheckBoxConfig(BaseWidgetConfig, total=False):
    text: str
    size: int
    checked: bool
    value: bool
    color_back: ColorLike
    check_color: ColorLike
    border_color: ColorLike
    border: int
    spacing: int
    on_change: Callable[[bool], Any]


class ToggleSwitchConfig(BaseWidgetConfig, total=False):
    text: str
    width: int
    height: int
    value: bool
    checked: bool
    off_color: ColorLike
    on_color: ColorLike
    knob_color: ColorLike
    spacing: int
    on_change: Callable[[bool], Any]


class SliderConfig(BaseWidgetConfig, total=False):
    orientation: str
    type_of_orientation: str
    min_value: float
    max_value: float
    step: float
    value: float
    show_value: bool
    label: str
    text: str
    track_color: ColorLike
    fill_color: ColorLike
    thumb_color: ColorLike
    thumb_radius: int
    on_change: Callable[[float], Any]


class ProgressBarConfig(BaseWidgetConfig, total=False):
    min_value: float
    max_value: float
    value: float
    smooth_speed: float
    color_back: ColorLike
    fill_color: ColorLike
    border_color: ColorLike
    border: int
    border_radius: int
    show_text: bool
    show_percentage: bool
    label: str
    text: str
    width: int
    height: int


class ImageConfig(BaseWidgetConfig, total=False):
    image: pygame.Surface | str
    surface: pygame.Surface | str
    size: tuple[int, int]
    border_color: ColorLike
    border: int


class ImageButtonConfig(ImageConfig, total=False):
    pressed_color: ColorLike


class RadioButtonConfig(BaseWidgetConfig, total=False):
    text: str
    value: Any
    radius: int
    selected: bool
    color_back: ColorLike
    active_color: ColorLike
    border_color: ColorLike
    spacing: int
    group: Any
    on_change: Callable[[Any], Any]


class NumberSpinnerConfig(BaseWidgetConfig, total=False):
    min_value: float
    max_value: float
    step: float
    value: float
    width: int
    height: int
    color_back: ColorLike
    button_color: ColorLike
    border_color: ColorLike
    on_change: Callable[[float], Any]


class KeybindButtonConfig(BaseWidgetConfig, total=False):
    action_label: str
    label: str
    key: int
    width: int
    height: int
    color_back: ColorLike
    listening_color: ColorLike
    border_color: ColorLike
    allow_gamepad: bool
    on_change: Callable[[int], Any]


class TooltipConfig(BaseWidgetConfig, total=False):
    text: str
    color_back: ColorLike
    border_color: ColorLike
    border: int
    padding: int
    delay_ms: int
    offset: tuple[int, int]
    target: Any


class PanelConfig(BaseWidgetConfig, total=False):
    title: str
    text: str
    width: int
    height: int
    draggable: bool
    clip_children: bool
    opaque: bool
    clamp_to_screen: bool
    color_back: ColorLike
    header_color: ColorLike
    border_color: ColorLike
    border: int
    border_radius: int
    header_height: int
    children: list[Any]


class ModalConfig(PanelConfig, total=False):
    message: str
    overlay_alpha: int
    block_background: bool
    confirm_text: str
    cancel_text: str
    on_confirm: Callable[[], Any]
    on_cancel: Callable[[], Any]


class StackLayoutConfig(BaseWidgetConfig, total=False):
    orientation: str
    spacing: int
    padding: int
    children: list[Any]


class GridLayoutConfig(BaseWidgetConfig, total=False):
    columns: int
    cell_size: tuple[int, int]
    spacing: int
    spacing_x: int
    spacing_y: int
    padding: int
    children: list[Any]


class TabContainerConfig(BaseWidgetConfig, total=False):
    width: int
    height: int
    tab_height: int
    color_back: ColorLike
    tab_color: ColorLike
    active_tab_color: ColorLike
    border_color: ColorLike
    border: int
    opaque: bool
    tabs: list[str]


class UIManagerConfig(TypedDict, total=False):
    screen: pygame.Surface
    window: Any
    font: pygame.font.Font
    tooltip_delay_ms: int
    navigation: bool
    base_resolution: tuple[int, int]
    auto_resize: bool


class FactoryConfig(TypedDict, total=False):
    screen: pygame.Surface
    window: Any
    font: pygame.font.Font
    color: ColorLike
    hover_color: ColorLike
    color_back: ColorLike
    sound_hover: Any
    sound_touch: Any
    modern_style: bool
    theme: Any
