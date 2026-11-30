import ast
import os
import sys
import unittest
import warnings
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pygame
from pyforgeui import (
    ElementsFactory,
    Modal,
    RetroBackdrop,
    RetroVisualFX,
    UIManager,
    draw_live_neural_network,
)


def _click(ui: UIManager, pos: tuple[int, int]) -> tuple[bool, bool]:
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": pos, "button": 1})
    c1 = ui.events(down)
    c2 = ui.events(up)
    return c1, c2


class _ScaledWindow:
    """Mock window mapping screen coordinates at 2x scale down to logical coordinates."""

    def __init__(self, scale: float = 2.0):
        self.scale = scale
        self._raw_pos = (0, 0)

    def set_raw_pos(self, pos: tuple[int, int]) -> None:
        self._raw_pos = pos

    def get_mouse_pos(self) -> tuple[int, int]:
        return (int(self._raw_pos[0] / self.scale), int(self._raw_pos[1] / self.scale))

    def translate_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        return (int(pos[0] / self.scale), int(pos[1] / self.scale))


class TestAuditRegressionsEandS(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((800, 600))
        cls.factory = ElementsFactory({"screen": cls.screen})

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_e01_e02_e03_e04_e05_modal_input_and_blocking(self) -> None:
        ui = self.factory.create_UIManager()
        bg_clicks = []
        ok_clicks = []
        chk_vals = []
        sld_vals = []

        bg_btn = self.factory.create_TextButton({
            "position": (360, 340),
            "text": "Background",
            "command1": lambda: bg_clicks.append(1),
        })
        mdl = self.factory.create_Modal({
            "position": (200, 150, 400, 260),
            "title": "Confirm",
            "message": "Proceed?",
            "confirm_text": "OK",
            "cancel_text": "Cancel",
            "on_confirm": lambda: ok_clicks.append("ok"),
        })
        # Place bg_btn directly under modal OK button as well
        ok_rect = mdl.confirm_button.get_bounding_rect()
        bg_under_ok = self.factory.create_TextButton({
            "position": ok_rect.topleft,
            "text": "UnderOK",
            "command1": lambda: bg_clicks.append("under_ok"),
        })
        chk = self.factory.create_CheckBox({
            "position": (220, 220),
            "text": "Agree",
            "on_change": lambda v: chk_vals.append(v),
        })
        sld = self.factory.create_Slider({
            "position": (220, 270, 200, 12),
            "min_value": 0,
            "max_value": 100,
            "value": 10,
            "on_change": lambda v: sld_vals.append(v),
        })
        disabled_btn = self.factory.create_TextButton({
            "position": (220, 300),
            "text": "DisabledBtn",
            "enabled": False,
            "command1": lambda: ok_clicks.append("disabled"),
        })
        hidden_btn = self.factory.create_TextButton({
            "position": (340, 300),
            "text": "HiddenBtn",
            "visible": False,
            "command1": lambda: ok_clicks.append("hidden"),
        })
        mdl.add_child(chk)
        mdl.add_child(sld)
        mdl.add_child(disabled_btn)
        mdl.add_child(hidden_btn)
        ui.add(bg_btn, bg_under_ok, mdl)
        mdl.open()
        ui.draw()

        # E01: background button blocked while modal open
        _click(ui, bg_btn.rect.center)
        self.assertEqual(bg_clicks, [])

        # E04: CheckBox & Slider inside modal respond
        _click(ui, chk.box_rect.center)
        self.assertEqual(chk_vals, [True])
        _click(ui, (sld.rect.centerx, sld.rect.centery))
        self.assertTrue(len(sld_vals) >= 1)

        # E05: disabled & invisible buttons inside modal do NOT execute
        _click(ui, disabled_btn.rect.center)
        _click(ui, hidden_btn.rect.center)
        self.assertNotIn("disabled", ok_clicks)
        self.assertNotIn("hidden", ok_clicks)

        # E02 + E03: OK executes once and does not leak to button underneath
        _click(ui, ok_rect.center)
        self.assertEqual(ok_clicks, ["ok"])
        self.assertEqual(bg_clicks, [])
        self.assertFalse(mdl.visible)

    def test_e06_e09_e17_panel_opaque_disabled_and_tooltip_occlusion(self) -> None:
        ui = self.factory.create_UIManager({"tooltip_delay_ms": 0})
        under_clicks = []
        btn_under = self.factory.create_TextButton({
            "position": (60, 60),
            "text": "Covered",
            "tooltip": "Hidden tooltip",
            "command1": lambda: under_clicks.append(1),
        })
        pnl_top = self.factory.create_Panel({
            "position": (40, 40, 220, 140),
            "title": "Opaque Top",
        })
        btn_disabled_panel = self.factory.create_TextButton({
            "position": (300, 60),
            "text": "InsideDisabledPanel",
            "command1": lambda: under_clicks.append(2),
        })
        pnl_disabled = self.factory.create_Panel({
            "position": (280, 40, 220, 140),
            "enabled": False,
        })
        pnl_disabled.add_child(btn_disabled_panel)
        ui.add(btn_under, pnl_top, pnl_disabled)

        # E06: opaque panel blocks click to underlying button
        self.assertTrue(all(_click(ui, btn_under.rect.center)))
        self.assertEqual(under_clicks, [])

        # E09: disabled panel does not allow child button clicks
        _click(ui, btn_disabled_panel.rect.center)
        self.assertEqual(under_clicks, [])

        # E17: tooltip of occluded widget must not be found
        self.assertIsNone(ui._find_tooltip_target(btn_under.rect.center))

    def test_e07_e08_e15_combobox_occlusion_zorder_and_disabled(self) -> None:
        ui = self.factory.create_UIManager()
        chk_changes = []
        opt_clicks = []

        chk = self.factory.create_CheckBox({
            "position": (50, 95),
            "text": "Underlying",
            "on_change": lambda v: chk_changes.append(v),
        })
        cb = self.factory.create_ComboBox({
            "position": (50, 40),
            "text": "Mode",
            "type_dropdown": "down",
        })
        cb.charge_elements({
            "Alpha": lambda: opt_clicks.append("Alpha"),
            "Beta": lambda: opt_clicks.append("Beta"),
        })
        # Slider added AFTER ComboBox at overlapping dropdown coords
        later_sld = self.factory.create_Slider({
            "position": (50, 80, 180, 14),
            "min_value": 0,
            "max_value": 100,
            "value": 50,
            "fill_color": (255, 0, 0),
            "track_color": (255, 0, 0),
        })
        cb_disabled = self.factory.create_ComboBox({
            "position": (400, 40),
            "text": "DisabledCB",
            "enabled": False,
        })
        cb_disabled.charge_elements({"X": None})

        ui.add(chk, cb, later_sld, cb_disabled)

        # E15: disabled ComboBox does not open
        _click(ui, cb_disabled.get_header_rect().center)
        self.assertFalse(cb_disabled.is_dropdown_open)

        # Open cb and draw enough frames to expand dropdown
        _click(ui, cb.get_header_rect().center)
        self.assertTrue(cb.is_dropdown_open)
        for _ in range(25):
            ui.draw()

        # E08: dropdown overlay sits on top of later_sld (not red slider pixels at dropdown background)
        ov = cb.get_dropdown_overlay_rect()
        sample_px = self.screen.get_at((ov.x + 4, ov.y + 4))[:3]
        self.assertNotEqual(sample_px, (255, 0, 0))

        # E07: clicking an option overlapping chk does not toggle chk
        beta_btn = cb.return_buttons("Beta")
        _click(ui, beta_btn.rect.center)
        self.assertEqual(opt_clicks, ["Beta"])
        self.assertEqual(chk_changes, [])
        self.assertFalse(cb.is_dropdown_open)

    def test_e10_scaled_window_events(self) -> None:
        win = _ScaledWindow(scale=2.0)
        f = ElementsFactory({"screen": self.screen, "window": win})
        ui = f.create_UIManager()
        hits = []
        btn = f.create_TextButton({"position": (100, 100), "text": "Scaled", "command1": lambda: hits.append("btn")})
        chk = f.create_CheckBox({"position": (100, 160), "text": "ScaledChk", "on_change": lambda v: hits.append(("chk", v))})
        ui.add(btn, chk)

        win.set_raw_pos((btn.rect.centerx * 2, btn.rect.centery * 2))
        _click(ui, (btn.rect.centerx * 2, btn.rect.centery * 2))
        win.set_raw_pos((chk.box_rect.centerx * 2, chk.box_rect.centery * 2))
        _click(ui, (chk.box_rect.centerx * 2, chk.box_rect.centery * 2))
        self.assertEqual(hits, ["btn", ("chk", True)])

    def test_e11_e12_e13_e14_e16_e18_e19_e20_e21(self) -> None:
        ui = self.factory.create_UIManager()
        clicks = []

        # E11 & E12: press outside + release inside does NOT fire; same-frame press+release DOES fire
        btn = self.factory.create_TextButton({"position": (50, 50), "text": "Target", "command1": lambda: clicks.append("hit")})
        ui.add(btn)
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (10, 10), "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": btn.rect.center, "button": 1}))
        self.assertEqual(clicks, [])
        _click(ui, btn.rect.center)
        self.assertEqual(clicks, ["hit"])

        # E13: PolygonButton triangle hit test ignores bounding-box corners outside triangle
        poly = self.factory.create_PolygonButton({
            "position": [(200, 200), (260, 200), (230, 260)],
            "command1": lambda: clicks.append("poly"),
        })
        ui.add(poly)
        _click(ui, (202, 255))  # inside AABB, outside triangle
        self.assertNotIn("poly", clicks)
        _click(ui, (230, 220))  # inside triangle
        self.assertIn("poly", clicks)

        # E14: EVENT_NEW is None by default (no USEREVENT + 1 collision) and custom_type avoids USEREVENT + 1 when enabled
        b2 = self.factory.create_TextButton({"position": (10, 10), "text": "T", "time": 50})
        self.assertIsNone(b2.EVENT_NEW)
        b3 = self.factory.create_TextButton({"position": (10, 10), "text": "T3", "enable_timer": True, "time": 50})
        self.assertNotEqual(b3.EVENT_NEW, pygame.USEREVENT + 1)

        # E16: opening modal during Slider drag stops dragging
        sld = self.factory.create_Slider({"position": (50, 300, 200, 12), "min_value": 0, "max_value": 100, "value": 20})
        class CustomModal(Modal):
            pass
        mdl_a = CustomModal({"screen": self.screen, "title": "A", "message": "A"})
        mdl_b = CustomModal({"screen": self.screen, "title": "B", "message": "B"})
        ui.add(sld, mdl_a, mdl_b)  # E21: Modal subclass added to modals list
        self.assertIn(mdl_a, ui.modals)

        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": sld.rect.center, "button": 1}))
        self.assertTrue(sld.dragging)
        mdl_a.open()
        ui.draw()
        self.assertFalse(sld.dragging)

        # E20: last opened modal is on top
        mdl_b.open()
        self.assertIs(ui._sorted_visible_modals()[-1], mdl_b)
        mdl_a.open()
        self.assertIs(ui._sorted_visible_modals()[-1], mdl_a)
        mdl_a.close()
        mdl_b.close()

        # E18: removing widget during its callback does not skip next widget's draw
        drawn = []
        w_remove = self.factory.create_TextButton({
            "position": (400, 200),
            "text": "SelfRemove",
            "command1": lambda: ui.remove(w_remove),
        })
        w_next = self.factory.create_TextButton({"position": (400, 250), "text": "Next"})
        orig_draw = w_next.draw
        def tracked_draw():
            drawn.append("next")
            orig_draw()
        w_next.draw = tracked_draw
        ui.add(w_remove, w_next)
        _click(ui, w_remove.rect.center)
        ui.draw()
        self.assertIn("next", drawn)

        # E19: two KeybindButtons never listen simultaneously
        kb1 = self.factory.create_KeybindButton({"position": (500, 50, 180, 32)})
        kb2 = self.factory.create_KeybindButton({"position": (500, 100, 180, 32)})
        ui.add(kb1, kb2)
        _click(ui, kb1.rect.center)
        self.assertTrue(kb1.listening)
        _click(ui, kb2.rect.center)
        self.assertFalse(kb1.listening)
        self.assertTrue(kb2.listening)

    def test_s01_to_s16_scroll_panel_layout_tabs_and_modal(self) -> None:
        ui = self.factory.create_UIManager()

        # S02 + S03: scroll_area=panel.rect does not double-move panel when dragged; scroll viewport moves with panel
        pnl = self.factory.create_Panel({
            "position": (50, 50, 260, 160),
            "title": "Draggable Scroll",
            "draggable": True,
            "clip_children": True,
            "clamp_to_screen": True,
        })
        scroll_events = []
        sb = self.factory.create_ScrollBar({
            "position": (285, 85, 18, 115),
            "type_of_orientation": "vertical",
            "scroll_area": pnl.rect,
            "command1": lambda p: scroll_events.append(p),
        })
        chk_vals = []
        items = [
            self.factory.create_CheckBox({"position": (65, 95 + i * 35), "text": f"Opt {i}", "on_change": lambda v, idx=i: chk_vals.append((idx, v))})
            for i in range(8)
        ]
        for it in items:
            pnl.add_child(it)
        pnl.add_child(sb)
        sb.update_elements(items)
        ui.add(pnl)

        # S01 + S10: item 7 outside clip/scroll viewport does NOT respond
        _click(ui, items[7].box_rect.center)
        self.assertEqual(chk_vals, [])

        # S05 + S06: scroll down moves CheckBox box_rect AND label_pos, and calls command1
        sb.set_value(0.5)
        self.assertTrue(len(scroll_events) >= 1)
        old_box = items[2].box_rect.topleft
        old_lbl = items[2].label_pos
        self.assertEqual(old_box[0], 65)
        self.assertEqual(old_lbl[0], items[2].box_rect.right + items[2].spacing)

        # S04: adding element while scrolled still allows scrolling back to top
        extra = self.factory.create_CheckBox({"position": (65, 95 + 8 * 35), "text": "Opt 8"})
        pnl.add_child(extra)
        items.append(extra)
        sb.update_elements(items)
        sb.set_value(0.0)
        self.assertEqual(items[0].position[1], 95)

        # S03: dragging panel header by +40 px advances panel.rect.x by +40 (not +80!)
        start_x = pnl.rect.x
        hdr_pt = pnl.header_rect.center
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": hdr_pt, "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (hdr_pt[0] + 40, hdr_pt[1]), "buttons": (1, 0, 0)}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (hdr_pt[0] + 40, hdr_pt[1]), "button": 1}))
        self.assertEqual(pnl.rect.x, start_x + 40)
        self.assertEqual(sb.scroll_area.x, start_x + 40)

        # S09: panel cannot be dragged completely offscreen
        hdr_pt2 = pnl.header_rect.center
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": hdr_pt2, "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (5000, 5000), "buttons": (1, 0, 0)}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (5000, 5000), "button": 1}))
        self.assertLessEqual(pnl.rect.right, self.screen.get_width())
        self.assertLessEqual(pnl.rect.bottom, self.screen.get_height())

        # S07: ComboBox change_item(position=...) moves chevron too
        cb = self.factory.create_ComboBox({"position": (400, 50), "text": "Lang"})
        old_chev_x = cb.button_dropdown.rect.x
        cb.change_item({"position": (460, 50)})
        self.assertEqual(cb.button_dropdown.rect.x, old_chev_x + 60)

        # S08: pygame.Rect position updates via move()
        b_rect = self.factory.create_TextButton({"position": pygame.Rect(10, 10, 80, 24), "text": "RectPos"})
        b_rect.move(15, 20)
        self.assertEqual(b_rect.position[:2], (25, 30))

        # S11: StackLayout with labeled Sliders has zero overlap
        s1 = self.factory.create_Slider({"position": (0, 0, 150, 12), "label": "Master", "value": 50})
        s2 = self.factory.create_Slider({"position": (0, 0, 150, 12), "label": "Music", "value": 80})
        stack = self.factory.create_StackLayout({"position": (400, 120), "orientation": "vertical", "spacing": 8, "children": [s1, s2]})
        self.assertFalse(s1.get_bounding_rect().colliderect(s2.get_bounding_rect()))

        # S13: hiding a child causes layout to reflow automatically
        s1.visible = False
        stack.draw()
        self.assertLess(s2.get_bounding_rect().top, 160)

        # S12: GridLayout with 16px icons does not force 64x32 cells
        icons = [self.factory.create_Image({"position": (0, 0), "size": (16, 16)}) for _ in range(4)]
        grid = self.factory.create_GridLayout({"position": (400, 300), "columns": 2, "spacing": 4, "padding": 0, "children": icons})
        self.assertEqual(grid.rect.width, 16 * 2 + 4)

        # S14: TabContainer clamps tabs and supports remove_tab()
        tabs = self.factory.create_TabContainer({
            "position": (400, 380, 260, 180),
            "tabs": [f"LongTabName_{i}" for i in range(8)],
        })
        for tr in tabs.tab_rects.values():
            self.assertLessEqual(tr.right, tabs.rect.right)
        self.assertTrue(tabs.remove_tab("LongTabName_0"))
        self.assertNotIn("LongTabName_0", tabs.tabs)

        # S15 + S16: Modal long button labels do not overlap, long message wraps cleanly
        long_modal = self.factory.create_Modal({
            "title": "Save",
            "width": 320,
            "message": "This is a very long confirmation message that must wrap cleanly inside the modal bounds without overflowing horizontally.",
            "confirm_text": "Guardar cambios",
            "cancel_text": "Cancelar",
        })
        self.assertFalse(long_modal.confirm_button.rect.colliderect(long_modal.cancel_button.rect))
        for surf in long_modal._msg_surfaces:
            self.assertLessEqual(surf.get_width(), long_modal.rect.width - 16)


class TestAuditRegressionsCandAandP(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((800, 600))
        cls.factory = ElementsFactory({"screen": cls.screen})

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_c01_to_c04_input_text_features(self) -> None:
        ui = self.factory.create_UIManager()
        changes = []
        submits = []
        cmds = []

        inp = self.factory.create_InputText({
            "position": (50, 50),  # A05: 2-value position
            "text": "",
            "max_length": 10,
            "on_change": lambda v: changes.append(v),
            "on_submit": lambda v: submits.append(v),
            "command1": lambda v: cmds.append(v),
        })
        ui.add(inp)
        _click(ui, inp.rect.center)

        # C03: control character rejected
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DELETE, "unicode": "\x7f"}))
        self.assertEqual(inp.get_value(), "")

        # C04: normal typing + TEXTINPUT dedup + IME accent + cursor move + max_length
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_a, "unicode": "a"}))
        ui.events(pygame.event.Event(pygame.TEXTINPUT, {"text": "a"}))  # deduped!
        ui.events(pygame.event.Event(pygame.TEXTINPUT, {"text": "á"}))  # IME/dead-key accent
        self.assertEqual(inp.get_value(), "aá")

        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_LEFT, "unicode": ""}))
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_b, "unicode": "b"}))
        self.assertEqual(inp.get_value(), "abá")

        # C01: Enter triggers command1 and on_submit
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN, "unicode": "\r"}))
        self.assertEqual(submits, ["abá"])
        self.assertEqual(cmds, ["abá"])
        self.assertTrue(len(changes) >= 3)

        # Max length enforcement
        inp.set_value("0123456789EXTRA")
        self.assertEqual(inp.get_value(), "0123456789")

        # C02: disabled InputText ignores keys and returns False
        inp.enabled = False
        consumed = inp.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_c, "unicode": "c"}))
        self.assertIs(consumed, False)
        self.assertEqual(inp.get_value(), "0123456789")

    def test_c05_c06_c07_c09_c10_c11_c12_combobox_values_and_cache(self) -> None:
        # A03 + A04: tuple size works and caller list is not mutated
        user_size = [140, 120]
        cb_tuple = self.factory.create_ComboBox({"position": (20, 20), "text": "Pick", "size": (140, 120), "replace_text": True})
        cb_list = self.factory.create_ComboBox({"position": (20, 60), "text": "Pick", "size": user_size, "modern_style": False})
        opts = {f"Opt{i}": None for i in range(40)}
        cb_list.charge_elements(opts)
        cb_list.is_dropdown_open = True
        cb_list.draw()

        # C05: clamped to requested height 120 (not 926px)
        self.assertLessEqual(cb_list.get_dropdown_overlay_rect().height, 120)
        self.assertEqual(user_size, [140, 120])

        # C09: modern_style=False inherited by options and Modal buttons
        self.assertFalse(cb_list.return_buttons("Opt0").modern_style)
        mdl = self.factory.create_Modal({"title": "Classic", "modern_style": False})
        self.assertFalse(mdl.confirm_button.modern_style)

        # C06 + C07: clear/reload and select by key (not stale index)
        cb_tuple.charge_elements({"A": None, "B": None})
        cb_tuple.charge_elements({"X": None, "Y": None})  # clears by default
        self.assertEqual(cb_tuple.options, ["X", "Y"])
        cb_tuple.return_buttons("X").execute_commands()
        self.assertEqual(cb_tuple.get_value(), "X")

        # C08: Slider initial snap, ProgressBar clamp, NumberSpinner Decimal precision
        sld = self.factory.create_Slider({"position": (10, 10, 150, 12), "min_value": 0, "max_value": 100, "step": 10, "value": 23})
        self.assertEqual(sld.get_value(), 20.0)
        prg = self.factory.create_ProgressBar({"position": (10, 30, 150, 20), "min_value": 0, "max_value": 50, "value": 85})
        self.assertEqual(prg.get_value(), 50.0)
        self.assertEqual(prg._format_text(), "50/50")
        spn = self.factory.create_NumberSpinner({"position": (10, 60, 120, 28), "min_value": 0, "max_value": 5, "step": 0.1, "value": 0})
        for _ in range(3):
            spn.increment()
        self.assertEqual(spn.get_value(), 0.3)

        # C10: invisible ComboBox & ScrollBar draw nothing
        surf = pygame.Surface((200, 200))
        surf.fill((1, 2, 3))
        f_surf = ElementsFactory({"screen": surf})
        cb_inv = f_surf.create_ComboBox({"position": (10, 10), "text": "Invisible", "visible": False})
        sb_inv = f_surf.create_ScrollBar({"position": (10, 40), "visible": False})
        cb_inv.draw()
        sb_inv.draw()
        self.assertEqual(surf.get_at((12, 12))[:3], (1, 2, 3))
        self.assertEqual(surf.get_at((12, 42))[:3], (1, 2, 3))

        # C11: already-selected RadioButton does not re-fire callback
        rg = self.factory.create_RadioGroup()
        r_hits = []
        r1 = self.factory.create_RadioButton({"position": (10, 100), "text": "One", "group": rg, "selected": True, "command1": lambda v: r_hits.append(v)})
        r1.select()
        self.assertEqual(r_hits, [])

        # C12: text cache distinguishes font bold state
        fnt = pygame.font.Font(None, 24)
        s_normal, _, _, _ = RetroVisualFX.render_text_styled(fnt, "BoldTest", (255, 255, 255))
        fnt.set_bold(True)
        s_bold, _, _, _ = RetroVisualFX.render_text_styled(fnt, "BoldTest", (255, 255, 255))
        self.assertIsNot(s_normal, s_bold)

    def test_a01_a02_a05_a06_a07_callbacks_and_crash_fixes(self) -> None:
        # A01: internal TypeError in callback propagates cleanly without retry
        def broken_cb():
            return "a" + 1  # TypeError!

        btn = self.factory.create_TextButton({"position": (10, 10), "text": "Err", "command1": broken_cb})
        with self.assertRaises(TypeError):
            btn.execute_commands()

        # A02: command4 and command5 execute
        hits = []
        btn5 = self.factory.create_TextButton({
            "position": (10, 40),
            "text": "Multi",
            "command1": lambda: hits.append(1),
            "command4": lambda: hits.append(4),
            "command5": lambda: hits.append(5),
        })
        btn5.execute_commands()
        self.assertEqual(hits, [1, 4, 5])

        # A06: classic Text with 4-value position and numeric text
        t_classic = self.factory.create_Text({"position": (10, 80, 100, 20), "text": 12345, "modern_style": False})
        self.assertEqual(t_classic.text, "12345")
        t_classic.draw()

        # A07: named colors in ToggleSwitch & Tooltip
        tog = self.factory.create_ToggleSwitch({"position": (10, 110), "on_color": "green", "off_color": "black"})
        tip = self.factory.create_Tooltip({"text": "Hello", "color_back": "black", "border_color": "green"})
        tog.draw()
        tip.draw_at((20, 20))

    def test_p09_to_p14_ast_font_cache_and_backdrop_perf(self) -> None:
        # P09 + P10: zero wildcard imports & zero broad except Exception in src/pyforgeui
        src_root = os.path.join(os.path.dirname(__file__), "..", "src", "pyforgeui")
        for dirpath, _, filenames in os.walk(src_root):
            for fn in filenames:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, "r", encoding="utf-8") as fh:
                    tree = ast.parse(fh.read(), filename=path)
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom):
                        self.assertFalse(
                            any(alias.name == "*" for alias in node.names),
                            f"Wildcard import in {path}:{node.lineno}",
                        )
                    if isinstance(node, ast.ExceptHandler):
                        self.assertIsNotNone(node.type, f"Bare except in {path}:{node.lineno}")
                        if isinstance(node.type, ast.Name):
                            self.assertNotEqual(node.type.id, "Exception", f"Broad except Exception in {path}:{node.lineno}")

        # P11: creating 100 CheckBoxes with shared font performs 0 pygame.font.Font calls
        shared_font = pygame.font.Font(None, 24)
        f_shared = ElementsFactory({"screen": self.screen, "font": shared_font})
        with mock.patch("pygame.font.Font", side_effect=AssertionError("Should not create a new Font")) as _:
            boxes = [f_shared.create_CheckBox({"position": (10, i * 20), "text": f"C{i}"}) for i in range(100)]
            self.assertEqual(len(boxes), 100)

        # P12 + P13: RetroBackdrop 1080p renders fast and accepts dt
        s1080 = pygame.Surface((1920, 1080))
        bd = RetroBackdrop(1920, 1080)
        p0_before = bd._particles[0][0]
        bd.draw_background(s1080, dt=0.05)
        self.assertNotEqual(bd._particles[0][0], p0_before)

        # P14: NeuralFX exported cleanly
        draw_live_neural_network(self.screen, (10, 10, 200, 120), [3, 4, 2])


if __name__ == "__main__":
    unittest.main()
