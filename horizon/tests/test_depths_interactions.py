"""Controller-only checks for depth-preserving lamp interactions."""
import unittest
from io import BytesIO

from pyboy import PyBoy

from depths.build import cartridge
from depths.layout import parse
from depths.replay import Display


def specimen(kind):
    nights = []
    for distance in (1, 2, 4):
        row = list('#>....MO#')
        if kind == 'M':
            row[6] = '.'
        row[distance + 1] = kind
        nights.append({'name': 'DEPTH ' + str(distance), 'light': 'tide',
                       'music': 'off', 'rows': ['#########', ''.join(row)] + ['#########'] * 7})
    return {'title': 'LAMP DEPTH', 'nights': nights}


class ProjectedInteractions(unittest.TestCase):
    def test_calls_keep_the_projected_scale_and_fit_native_scanlines(self):
        for kind in ('M', '!'):
            spec = specimen(kind)
            rom = cartridge(spec)
            _, nights = parse(spec)
            game = PyBoy(BytesIO(rom), window='null', sound_emulated=False)
            game.set_emulation_speed(0)
            display = Display(rom, nights)
            m = game.memory
            try:
                game.tick(205, True, False)
                def step(count=1, key=''):
                    if key:
                        game.button_press(key)
                    for _ in range(count):
                        expected, _ = display.predict(m)
                        game.tick(1, True, False)
                        display.check(expected, game.screen.ndarray, display.checked)
                    if key:
                        game.button_release(key)
                for night_index, size in enumerate((3, 1, 0)):
                    self.assertEqual(m[0xC501], night_index)
                    step(1, 'a')
                    step(8)
                    self.assertEqual(m[0xC500], 1)
                    step(1, 'a')
                    step(1)
                    self.assertGreater(m[0xC509], 20)
                    if kind == 'M':
                        self.assertEqual(m[0, 0x99AC], 36, 'Count waits for landing')
                    # Chart is followed by the captured actor, before the lamp.
                    # Top-row tile independently identifies the native scale.
                    tiles = [m[a+2] for a in range(0xFE00, 0xFEA0, 4) if 0 < m[a] < 112]
                    actor = next(t for t in tiles if t < 80)
                    base = 40 if kind == '!' else actor // 20 * 20
                    self.assertEqual(actor - base, (12, 2, 0)[night_index])
                    step(29)
                    self.assertEqual(m[0xC509], 0)
                    if kind == 'M':
                        self.assertEqual(m[0, 0x99AC], 27, 'Landed moth is counted')
                    self.assertLessEqual(display.peak_objects, 10)
                    step(1, 'start'); step(3)
                    step(1, 'b'); step(8)
                    if night_index < 2:
                        step(1, 'right'); step(8)
                self.assertGreater(display.checked, 150)
            finally:
                game.stop(False)


if __name__ == '__main__':
    unittest.main()
