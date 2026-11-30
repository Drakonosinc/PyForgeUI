import math
import pygame
from ._utils import normalize_color


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, float(t)))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _brighten(color: tuple[int, int, int], amount: int = 45) -> tuple[int, int, int]:
    r, g, b = normalize_color(color)
    return (min(255, r + amount), min(255, g + amount), min(255, b + amount))


def _draw_hud_frame_local(
    screen: pygame.Surface,
    rect: pygame.Rect | tuple,
    accent_color: tuple[int, int, int] = (56, 189, 248),
    bg_color: tuple[int, int, int] = (10, 15, 30),
    bg_alpha: int = 165,
    border_radius: int = 8,
    corner_size: int = 12,
    glow: bool = True,
) -> None:
    r = pygame.Rect(rect) if not isinstance(rect, pygame.Rect) else rect
    if r.width <= 0 or r.height <= 0:
        return
    acc = normalize_color(accent_color)
    bg = normalize_color(bg_color, (10, 15, 30))

    pad = 6
    surf = pygame.Surface((r.width + pad * 2, r.height + pad * 2), pygame.SRCALPHA)
    local = pygame.Rect(pad, pad, r.width, r.height)

    pygame.draw.rect(surf, (0, 0, 0, 130), local.move(3, 4), border_radius=border_radius)
    if glow:
        pygame.draw.rect(surf, (*acc, 36), local.inflate(4, 4), border_radius=border_radius + 2)
    pygame.draw.rect(surf, (*bg, bg_alpha), local, border_radius=border_radius)
    pygame.draw.rect(surf, (*acc, 85), local, 1, border_radius=border_radius)

    cl = min(corner_size, local.width // 3, local.height // 3)
    if cl >= 4:
        c_col = (*_brighten(acc, 40), 235)
        x0, y0, x1, y1 = local.left, local.top, local.right - 1, local.bottom - 1
        pygame.draw.lines(surf, c_col, False, [(x0, y0 + cl), (x0, y0), (x0 + cl, y0)], 2)
        pygame.draw.lines(surf, c_col, False, [(x1 - cl, y0), (x1, y0), (x1, y0 + cl)], 2)
        pygame.draw.lines(surf, c_col, False, [(x0, y1 - cl), (x0, y1), (x0 + cl, y1)], 2)
        pygame.draw.lines(surf, c_col, False, [(x1 - cl, y1), (x1, y1), (x1, y1 - cl)], 2)

    screen.blit(surf, (r.x - pad, r.y - pad))


def draw_synapse_network(
    screen: pygame.Surface,
    connections: list[tuple[tuple[int, int], tuple[int, int]]],
    network_buttons: list[list],
    accent_color=(56, 189, 248),
    secondary_color=(168, 85, 247),
    pulse_color=(255, 199, 51),
) -> None:
    """Draws a glowing neural network graph with animated energy pulses along synapses and glowing neuron nodes."""
    acc = normalize_color(accent_color)
    sec = normalize_color(secondary_color)
    pul = normalize_color(pulse_color)

    try:
        ticks = pygame.time.get_ticks()
    except pygame.error:
        ticks = 0

    for idx, (p1, p2) in enumerate(connections):
        t_col = _lerp_color(acc, sec, (idx % 7) / 6.0)
        pygame.draw.line(screen, t_col, p1, p2, 1)

        phase = ((ticks * 0.0012) + (idx * 0.17)) % 1.0
        px = int(p1[0] + (p2[0] - p1[0]) * phase)
        py = int(p1[1] + (p2[1] - p1[1]) * phase)
        pygame.draw.circle(screen, pul, (px, py), 2)

    num_layers = len(network_buttons)
    for l_idx, layer in enumerate(network_buttons):
        layer_ratio = l_idx / max(1, num_layers - 1)
        node_col = _lerp_color(acc, sec, layer_ratio)
        for btn in layer:
            bounds = btn.get_bounding_rect()
            cx, cy = bounds.centerx, bounds.centery
            halo_r = max(14, bounds.width // 2 + 6)
            halo_surf = pygame.Surface((halo_r * 2 + 4, halo_r * 2 + 4), pygame.SRCALPHA)
            center_local = (halo_r + 2, halo_r + 2)
            pygame.draw.circle(halo_surf, (*node_col, 55), center_local, halo_r)
            pygame.draw.circle(halo_surf, (*node_col, 130), center_local, halo_r - 3, 1)
            screen.blit(halo_surf, (cx - halo_r - 2, cy - halo_r - 2))
            btn.draw()


def draw_live_neural_network(
    screen: pygame.Surface,
    rect: pygame.Rect | tuple[int, int, int, int],
    layers_sizes: list[int] | tuple[int, ...],
    layer_activations: list | None = None,
    accent_color=(56, 189, 248),
    secondary_color=(168, 85, 247),
    pulse_color=(255, 199, 51),
    opacity: int = 120,
    show_frame: bool = True,
    max_visible_neurons: int = 8,
) -> None:
    """
    Draws a translucent, adaptive live neural network topology with real-time per-neuron
    activations, glowing square scanlined nodes, circular neon halos, and active synapse pulses.
    Automatically pools layers larger than `max_visible_neurons` into representative neuron banks.
    """
    r = pygame.Rect(rect) if not isinstance(rect, pygame.Rect) else rect
    if r.width <= 20 or r.height <= 20 or not layers_sizes or len(layers_sizes) < 2:
        return

    acc = normalize_color(accent_color)
    sec = normalize_color(secondary_color)
    pul = normalize_color(pulse_color)

    try:
        ticks = pygame.time.get_ticks()
    except pygame.error:
        ticks = 0

    panel = pygame.Surface((r.width, r.height), pygame.SRCALPHA)

    if show_frame:
        _draw_hud_frame_local(
            panel,
            (0, 0, r.width, r.height),
            accent_color=sec,
            bg_color=(8, 12, 26),
            bg_alpha=68,
            corner_size=12,
            glow=True,
        )

    num_layers = len(layers_sizes)
    pad_x = max(24, int(r.width * 0.06))
    pad_y = max(14, int(r.height * 0.06))
    left, right = pad_x, r.width - pad_x
    top, bottom = pad_y, r.height - pad_y

    x_positions = [
        int(left + i * (right - left) / max(1, num_layers - 1))
        for i in range(num_layers)
    ]

    layer_centers: list[list[tuple[int, int]]] = []
    layer_node_sizes: list[int] = []
    acts_per_layer: list[list[float]] = []

    for l_idx, raw_n in enumerate(layers_sizes):
        actual_n = max(1, int(raw_n))
        vis_n = min(actual_n, max(2, int(max_visible_neurons)))
        y_gap = (bottom - top) / (vis_n + 1)
        node_half = max(5, min(9, int(y_gap * 0.34)))
        layer_node_sizes.append(node_half)
        centers = [
            (x_positions[l_idx], int(top + (i + 1) * y_gap))
            for i in range(vis_n)
        ]
        layer_centers.append(centers)

        raw_acts = None
        if layer_activations is not None and l_idx < len(layer_activations):
            raw_acts = layer_activations[l_idx]

        layer_vals: list[float] = []
        if raw_acts is not None and len(raw_acts) > 0:
            n_raw = len(raw_acts)
            for i in range(vis_n):
                if n_raw > vis_n:
                    s_idx = int(i * n_raw / vis_n)
                    e_idx = max(s_idx + 1, int((i + 1) * n_raw / vis_n))
                    chunk = [
                        0.0 if (math.isnan(float(x)) or math.isinf(float(x))) else float(x)
                        for x in raw_acts[s_idx:e_idx]
                    ]
                    val = (max(chunk) * 0.65 + (sum(chunk) / len(chunk)) * 0.35) if chunk else 0.0
                elif i < n_raw:
                    val = float(raw_acts[i])
                    if math.isnan(val) or math.isinf(val):
                        val = 0.0
                else:
                    val = 0.2
                layer_vals.append(max(0.0, min(1.0, val)))
        else:
            for i in range(vis_n):
                wave = 0.35 + 0.25 * math.sin(ticks * 0.003 + l_idx * 0.8 + i * 0.6)
                layer_vals.append(max(0.0, min(1.0, wave)))
        acts_per_layer.append(layer_vals)

    conn_idx = 0
    for li in range(num_layers - 1):
        c_left = layer_centers[li]
        c_right = layer_centers[li + 1]
        a_left = acts_per_layer[li]
        a_right = acts_per_layer[li + 1]

        for i, p1 in enumerate(c_left):
            a1 = a_left[i]
            for j, p2 in enumerate(c_right):
                a2 = a_right[j]
                signal = max(0.0, min(1.0, a1 * a2))
                grad_t = (li + (conn_idx % 7) / 7.0) / max(1, num_layers - 1)
                base_col = _lerp_color(acc, sec, grad_t)
                active_tint = pul if signal > 0.65 else (130, 235, 255)
                syn_col = _lerp_color(base_col, active_tint, signal * 0.55)
                syn_alpha = int(38 + 182 * signal)
                pygame.draw.line(panel, (*syn_col, syn_alpha), p1, p2, 2 if signal > 0.68 else 1)

                if signal > 0.08:
                    speed = 0.0011 + 0.0007 * signal
                    phase = ((ticks * speed) + (conn_idx * 0.17)) % 1.0
                    px = int(p1[0] + (p2[0] - p1[0]) * phase)
                    py = int(p1[1] + (p2[1] - p1[1]) * phase)
                    p_alpha = int(90 + 165 * signal)
                    p_radius = 3 if signal > 0.65 else 2
                    pygame.draw.circle(panel, (*pul, p_alpha), (px, py), p_radius)

                conn_idx += 1

    for l_idx, centers in enumerate(layer_centers):
        layer_ratio = l_idx / max(1, num_layers - 1)
        base_node_col = _lerp_color(acc, sec, layer_ratio)
        node_half = layer_node_sizes[l_idx]
        acts = acts_per_layer[l_idx]
        is_output_layer = l_idx == num_layers - 1

        for n_idx, (cx, cy) in enumerate(centers):
            act = acts[n_idx]
            peak_col = pul if (is_output_layer and act > 0.55) else (110, 238, 255)
            halo_col = _lerp_color(base_node_col, peak_col, act * 0.75)

            halo_r = int(node_half + 4 + round(3 * act))
            pygame.draw.circle(panel, (*halo_col, int(24 + 76 * act)), (cx, cy), halo_r)
            pygame.draw.circle(panel, (*halo_col, int(70 + 150 * act)), (cx, cy), max(1, halo_r - 2), 1)

            fill_col = _lerp_color((20, 32, 56), (245, 252, 255), act)
            rim_col = _lerp_color(base_node_col, pul if (is_output_layer and act > 0.65) else (255, 255, 255), act)

            sq_rect = pygame.Rect(cx - node_half, cy - node_half, node_half * 2, node_half * 2)
            pygame.draw.rect(panel, (*fill_col, int(185 + 70 * act)), sq_rect)

            scan_col = _lerp_color((12, 20, 38), (155, 215, 250), act)
            for sy in range(sq_rect.top + 2, sq_rect.bottom - 1, 3):
                pygame.draw.line(
                    panel,
                    (*scan_col, int(145 + 85 * act)),
                    (sq_rect.left + 1, sy),
                    (sq_rect.right - 2, sy),
                    1,
                )

            pygame.draw.rect(panel, (*rim_col, int(195 + 60 * act)), sq_rect, 2)

    panel.set_alpha(max(20, min(255, int(opacity))))
    screen.blit(panel, r.topleft)
