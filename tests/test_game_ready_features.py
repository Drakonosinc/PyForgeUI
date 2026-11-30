import os
import sys
import unittest
import warnings

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pygame
from pyforgeui import ElementsFactory, Theme, UIManager


class TestGameReadyFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((800, 600))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_roadmap_contract_exact_snippet(self) -> None:
        called = {"jugar": 0, "sonido": [], "volumen": []}
        jugar = lambda: called.__setitem__("jugar", called["jugar"] + 1)
        set_sonido = lambda v: called["sonido"].append(v)
        set_volumen = lambda v: called["volumen"].append(v)

        f = ElementsFactory({"screen": self.screen})
        ui = f.create_UIManager()
        ui.add(
            f.create_TextButton({"position": (20, 20), "text": "Jugar", "command1": jugar}),
            f.create_CheckBox({"position": (20, 60), "text": "Sonido", "on_change": set_sonido}),
            f.create_Slider({"position": (20, 110), "label": "Volumen", "on_change": set_volumen}),
        )
        ui.draw()
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (30, 25), "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (30, 25), "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (28, 68), "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (110, 115), "button": 1}))
        ui.events(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (110, 115), "button": 1}))
        ui.draw()
        self.assertEqual(called["jugar"], 1)
        self.assertEqual(called["sonido"], [True])
        self.assertTrue(len(called["volumen"]) >= 1)

    def test_x01_x02_x03_x04_api_consistency_and_typo_warnings(self) -> None:
        f = ElementsFactory({"screen": self.screen})
        with warnings.catch_warnings(record=True) as rec:
            warnings.simplefilter("always")
            btn = f.create_TextButton({"positon": (10, 10), "text": "Typo"})
            self.assertTrue(any("positon" in str(w.message) and "position" in str(w.message) for w in rec))
            self.assertIsNotNone(btn)

        # X04: Text defaults detect_mouse=False, TextButton defaults detect_mouse=True
        lbl = f.create_Text({"position": (10, 10), "text": "Static"})
        self.assertFalse(lbl.detect_mouse)
        self.assertTrue(btn.detect_mouse)

        # X02 + F5: unified id + ui.values() + get_value/set_value/on_change
        ui = f.create_UIManager()
        chk = f.create_CheckBox({"id": "vsync", "position": (10, 50), "checked": False})
        tog = f.create_ToggleSwitch({"id": "fs", "position": (10, 80), "value": True})
        sld = f.create_Slider({"id": "vol", "position": (10, 120), "value": 40})
        spn = f.create_NumberSpinner({"id": "fov", "position": (10, 160), "value": 75})
        inp = f.create_InputText({"id": "hero", "position": (10, 200), "text": "Aria"})
        cb = f.create_ComboBox({"id": "diff", "position": (10, 240), "text": "Normal"})
        kb = f.create_KeybindButton({"id": "jump", "position": (10, 280), "key": pygame.K_SPACE})
        ui.add(chk, tog, sld, spn, inp, cb, kb)

        chk.set_value(True)
        cb.set_value("Hard")
        self.assertEqual(ui.values(), {
            "vsync": True,
            "fs": True,
            "vol": 40.0,
            "fov": 75,
            "hero": "Aria",
            "diff": "Hard",
            "jump": pygame.K_SPACE,
        })
        self.assertIs(ui.get_by_id("hero"), inp)

    def test_f6_theme_dict_and_presets(self) -> None:
        tema = {
            "*": {"color": (240, 240, 240), "hover_color": (100, 220, 255)},
            "TextButton": {"color": (56, 189, 248)},
            "Panel": {"color_back": (20, 25, 35)},
        }
        f = ElementsFactory({"screen": self.screen, "theme": tema})
        b = f.create_TextButton({"position": (10, 10), "text": "Themed"})
        p = f.create_Panel({"position": (10, 50, 100, 100)})
        self.assertEqual(b.color, (56, 189, 248))
        self.assertEqual(p.color_back, (20, 25, 35))

        f.set_theme(Theme.light())
        b_light = f.create_TextButton({"position": (10, 10), "text": "Light"})
        self.assertFalse(b_light.modern_style)
        self.assertEqual(b_light.color, (24, 28, 36))

    def test_f7_keyboard_gamepad_navigation_and_scaling(self) -> None:
        f = ElementsFactory({"screen": self.screen})
        ui = f.create_UIManager({"navigation": True, "base_resolution": (800, 600)})
        btn_hits = []
        btn = f.create_TextButton({"position": (100, 100), "text": "Start", "command1": lambda: btn_hits.append("start")})
        chk = f.create_CheckBox({"position": (100, 150), "text": "Music", "checked": False})
        sld = f.create_Slider({"position": (100, 200, 150, 12), "min_value": 0, "max_value": 100, "step": 10, "value": 30})
        kb = f.create_KeybindButton({"position": (100, 250, 180, 32)})
        anchored = f.create_TextButton({"position": (700, 540), "text": "Quit", "anchor": "bottom_right"})
        ui.add(btn, chk, sld, kb, anchored)

        # Tab -> focus btn -> Enter activates
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_TAB, "unicode": ""}))
        self.assertIs(ui.focused_widget, btn)
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN, "unicode": "\r"}))
        self.assertEqual(btn_hits, ["start"])

        # D-pad down -> focus chk -> Joy button 0 toggles
        ui.events(pygame.event.Event(pygame.JOYHATMOTION, {"joy": 0, "hat": 0, "value": (0, -1)}))
        self.assertIs(ui.focused_widget, chk)
        ui.events(pygame.event.Event(pygame.JOYBUTTONDOWN, {"joy": 0, "button": 0}))
        self.assertTrue(chk.get_value())

        # D-pad down -> focus sld -> Right arrow increments step
        ui.events(pygame.event.Event(pygame.JOYHATMOTION, {"joy": 0, "hat": 0, "value": (0, -1)}))
        self.assertIs(ui.focused_widget, sld)
        ui.events(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RIGHT, "unicode": ""}))
        self.assertEqual(sld.get_value(), 40.0)

        # KeybindButton accepts gamepad button
        kb.start_listening()
        ui.events(pygame.event.Event(pygame.JOYBUTTONDOWN, {"joy": 0, "button": 3}))
        self.assertEqual(kb.get_value(), "JOY_3")

        # Anchor resize moves bottom_right widget
        old_pos = anchored.position[:2]
        ui.events(pygame.event.Event(pygame.VIDEORESIZE, {"w": 1000, "h": 800, "size": (1000, 800)}))
        self.assertEqual(anchored.position[:2], (old_pos[0] + 200, old_pos[1] + 200))
        ui.draw()


if __name__ == "__main__":
    unittest.main()
