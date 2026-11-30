import difflib
import inspect
import re
import warnings
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import pygame

_FONT_CACHE: dict[int, pygame.font.Font] = {}
_COMMAND_KEY_RE = re.compile(r"^command(\d+)$")

COMMON_FACTORY_KEYS: frozenset[str] = frozenset({
    "screen",
    "window",
    "font",
    "color",
    "hover_color",
    "modern_style",
    "sound_hover",
    "sound_touch",
    "color_back",
    "theme",
})

BASE_WIDGET_KEYS: frozenset[str] = frozenset({
    "id",
    "position",
    "detect_mouse",
    "visible",
    "enabled",
    "tooltip",
    "states",
    "focusable",
    "anchor",
    "pressed",
    "repeat_button",
    "repeat_interval",
    "number_commands",
    "command",
    "commands",
    "time",
    "enable_timer",
}) | COMMON_FACTORY_KEYS


def clear_font_cache() -> None:
    """Clears the shared default font cache."""
    _FONT_CACHE.clear()


def get_default_font(size: int) -> pygame.font.Font:
    """Returns a cached default pygame Font for the requested point size."""
    key = max(1, int(size))
    if not pygame.font.get_init():
        pygame.font.init()
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        try:
            cached.get_height()
            return cached
        except pygame.error:
            _FONT_CACHE.clear()
    font = pygame.font.Font(None, key)
    _FONT_CACHE[key] = font
    return font


def invoke_callback(cb, *args) -> None:
    """Invokes a callback with *args only if its signature accepts them, without swallowing internal TypeErrors."""
    if not callable(cb):
        return
    if not args:
        cb()
        return
    try:
        sig = inspect.signature(cb)
    except (ValueError, TypeError):
        cb(*args)
        return
    try:
        sig.bind(*args)
    except TypeError:
        use_args = False
    else:
        use_args = True
    if use_args:
        cb(*args)
    else:
        cb()


def normalize_color(color, default: tuple[int, int, int] = (255, 255, 255)) -> tuple[int, int, int]:
    """Normalizes RGB tuples, lists, pygame.Color, or color strings (e.g. 'green', '#ff00aa') into an RGB 3-tuple."""
    if isinstance(color, pygame.Color):
        return (color.r, color.g, color.b)
    if isinstance(color, str):
        try:
            c = pygame.Color(color)
            return (c.r, c.g, c.b)
        except (ValueError, TypeError):
            return default
    if isinstance(color, (tuple, list)) and len(color) >= 3:
        return (
            max(0, min(255, int(color[0]))),
            max(0, min(255, int(color[1]))),
            max(0, min(255, int(color[2]))),
        )
    return default


def compute_dt(last_tick: int | None) -> tuple[float, int]:
    """Computes frame delta-time in seconds from pygame ticks, keeping headless zero-tick loops advancing."""
    try:
        now = pygame.time.get_ticks()
    except pygame.error:
        now = 0
    if last_tick is None or now <= last_tick:
        return (1.0 / 60.0, now)
    return (min(0.1, (now - last_tick) / 1000.0), now)


def step_toward(current: float, target: float, rate_at_60fps: float, dt: float, snap_eps: float = 0.01) -> float:
    """Smoothly advances a scalar toward target independently of frame rate."""
    if abs(target - current) <= snap_eps:
        return float(target)
    rate = max(0.0, min(0.9999, float(rate_at_60fps)))
    alpha = 1.0 - (1.0 - rate) ** (max(0.0, float(dt)) * 60.0)
    nxt = current + (target - current) * alpha
    return float(target) if abs(target - nxt) <= snap_eps else float(nxt)


def snap_value_to_step(value: float, min_value: float, max_value: float, step: float) -> float:
    """Clamps value to [min_value, max_value] and snaps cleanly to step using Decimal precision."""
    lo = float(min_value)
    hi = float(max_value)
    if hi < lo:
        hi = lo
    val = max(lo, min(hi, float(value)))
    if step <= 0:
        return val
    try:
        d_min = Decimal(str(lo))
        d_max = Decimal(str(hi))
        d_step = Decimal(str(step))
        d_val = Decimal(str(val))
        steps = ((d_val - d_min) / d_step).to_integral_value(rounding=ROUND_HALF_UP)
        snapped = d_min + steps * d_step
        snapped = max(d_min, min(d_max, snapped))
        return float(snapped)
    except (InvalidOperation, ValueError, ZeroDivisionError):
        return val


def step_decimal(current: float, delta: float, min_value: float, max_value: float, step: float = 0.0) -> float:
    """Adds delta to current with Decimal precision, clamps, and optionally snaps to step."""
    try:
        nxt = float(Decimal(str(current)) + Decimal(str(delta)))
    except (InvalidOperation, ValueError):
        nxt = float(current) + float(delta)
    return snap_value_to_step(nxt, min_value, max_value, step)


def point_in_polygon(point: tuple[float, float], vertices) -> bool:
    """Exact point-in-polygon check (inclusive of boundary segments) using ray casting."""
    if not vertices or len(vertices) < 3:
        return False
    px, py = float(point[0]), float(point[1])
    n = len(vertices)
    eps = 1e-6

    for i in range(n):
        x1, y1 = float(vertices[i][0]), float(vertices[i][1])
        x2, y2 = float(vertices[(i + 1) % n][0]), float(vertices[(i + 1) % n][1])
        dx, dy = x2 - x1, y2 - y1
        cross = abs((px - x1) * dy - (py - y1) * dx)
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq <= eps:
            if abs(px - x1) <= eps and abs(py - y1) <= eps:
                return True
        elif cross <= eps * max(1.0, seg_len_sq ** 0.5):
            dot = (px - x1) * dx + (py - y1) * dy
            if -eps <= dot <= seg_len_sq + eps:
                return True

    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = float(vertices[i][0]), float(vertices[i][1])
        xj, yj = float(vertices[j][0]), float(vertices[j][1])
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def wrap_text_lines(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    """Word-wraps text (and breaks over-long words) so each line fits within max_width pixels."""
    if not text:
        return []
    limit = max(1, int(max_width))
    out: list[str] = []
    for paragraph in str(text).split("\n"):
        if not paragraph:
            out.append("")
            continue
        words = paragraph.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}" if current else word
            if font.size(candidate)[0] <= limit:
                current = candidate
                continue
            if current:
                out.append(current)
                current = ""
            if font.size(word)[0] <= limit:
                current = word
            else:
                chunk = ""
                for ch in word:
                    if font.size(chunk + ch)[0] <= limit or not chunk:
                        chunk += ch
                    else:
                        out.append(chunk)
                        chunk = ch
                current = chunk
        if current or not out:
            out.append(current)
    return out


def ellipsize_text(font: pygame.font.Font, text: str, max_width: int) -> str:
    """Truncates text with '...' so rendered width stays within max_width."""
    s = str(text)
    limit = max(1, int(max_width))
    if font.size(s)[0] <= limit:
        return s
    suffix = "..." if font.size("...")[0] <= limit else (".." if font.size("..")[0] <= limit else "")
    trimmed = s
    while trimmed and font.size(trimmed + suffix)[0] > limit:
        trimmed = trimmed[:-1]
    return (trimmed + suffix) if trimmed else suffix


def collect_commands(config: dict) -> list:
    """Collects command callbacks from config supporting 'command', 'commands', and arbitrary 'command1..N'."""
    indexed: list[tuple[int, object]] = []
    for key, val in config.items():
        if isinstance(key, str):
            m = _COMMAND_KEY_RE.fullmatch(key)
            if m and val is not None:
                indexed.append((int(m.group(1)), val))
    indexed.sort(key=lambda item: item[0])
    commands = [val for _, val in indexed]
    if callable(config.get("command")):
        commands.insert(0, config["command"])
    extra = config.get("commands")
    if isinstance(extra, (list, tuple)):
        commands.extend(extra)
    return commands


def validate_config_keys(widget_name: str, config: dict, valid_keys: set[str] | frozenset[str], stacklevel: int = 3) -> None:
    """Emits a UserWarning with a typo suggestion when an unknown config key is passed."""
    if not isinstance(config, dict) or config.get("_skip_key_validation", False):
        return
    all_valid = set(valid_keys) | BASE_WIDGET_KEYS
    for key in config:
        if not isinstance(key, str) or key.startswith("_") or key in all_valid or _COMMAND_KEY_RE.fullmatch(key):
            continue
        matches = difflib.get_close_matches(key, sorted(all_valid), n=1, cutoff=0.6)
        hint = f" (did you mean '{matches[0]}'?)" if matches else ""
        warnings.warn(f"{widget_name}: unknown config key '{key}'{hint}", UserWarning, stacklevel=stacklevel)
