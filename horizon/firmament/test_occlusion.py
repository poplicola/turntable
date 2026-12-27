"""Opt-in landmark layering preserves layout sharing and existing marker priority."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from firmament import build, objects, replay, routes, world
from firmament.display import _tiles
from firmament.replay import signed

def _measure_depth_order(rom, spec, inputs, enabled):
    """Infer scene depth from authored world points, then inspect hardware OAM.

    Object identities use the compiled metasprites and their projected pixel
    masks. This does not read the compositor's insertion offsets or buffers.
    """
    from pyboy import PyBoy
    art = _tiles(rom[26624:30720], 16)
    g = PyBoy(BytesIO(rom), window='null', sound_emulated=False)
    g.set_emulation_speed(0)

    def object_at(pose, x, y):
        at = int.from_bytes(rom[24576 + pose * 2:24578 + pose * 2], 'little')
        w, half, n = rom[at:at + 3]
        x &= 255
        y &= 255
        if y - half & 255 >= 128 or y + half - 1 & 255 >= 144:
            return ([], None)
        cells = []
        mask = np.zeros((144, 160), bool)
        for j in range(0, n, 4):
            cy, cx, t, a = rom[at + 3 + j:at + 7 + j]
            sy = cy + y & 255
            sx = cx + x & 255
            if sx == 0 or sx >= 168:
                continue
            cells.append((sy, sx, t, a))
            tile = art[(64 if a & 8 else 0) + t // 2]
            if a & 32:
                tile = tile[:, ::-1]
            if a & 64:
                tile = tile[::-1]
            top = max(0, sy - 16)
            bottom = min(128, sy)
            left = max(0, sx - 8)
            right = min(160, sx)
            if top < bottom and left < right:
                mask[top:bottom, left:right] |= tile[top + 16 - sy:bottom + 16 - sy, left + 8 - sx:right + 8 - sx] != 0
        return (cells, mask)

    def index(oam, cells):
        if not cells:
            return None
        for k in range(len(oam) - len(cells) + 1):
            if oam[k:k + len(cells)] == cells:
                return k
        return None
    held = set()
    frames = stable = targets = overlaps = near = far = 0
    cases = []
    try:
        for item in inputs:
            now = set(item['buttons'].split())
            for k in held - now:
                g.button_release(k)
            for k in now - held:
                g.button_press(k)
            held = now
            for _ in range(item['frames']):
                g.tick(1, True, False)
                frames += 1
                m = g.memory
                s = list(m[50480:50512])
                if s[0] != 1:
                    continue
                stable += 1
                route = spec['routes'][s[7]]
                phase = s[3]
                gate = s[4]
                if gate >= len(route['gates']):
                    continue
                h = min(48, max(8, s[2] - signed(s[31])))
                horizon = 57 - (h - 8) * 2 // 5
                eye = 54 + h // 3
                lane = signed(s[1])
                camera = lane * 3 >> 3
                bend = route['gates'][gate - 1]['bend'] if gate else 0
                want = route['gates'][gate]['bend']
                look = bend + ((want - bend) * phase >> 8) + int(signed(s[15]) / 2)

                def scale(z):
                    return rom[23808 + z]

                def px(x, k):
                    return 80 - look + ((x - camera + look) * k + 32 >> 6)

                def py(y, k):
                    return horizon + ((eye - y) * k + 32 >> 6)
                tz = 340 - phase
                k = scale(tz)
                radius = (s[28] + 4) * k + 32 >> 6
                radius = min(20, max(4, radius))
                tc, tm = object_at(27 + radius if radius > 16 else 16 + radius, px(signed(s[10]), k), py(s[11], k))
                oam = [tuple(m[a:a + 4]) for a in range(65024, 65184, 4)]
                ti = index(oam, tc)
                if ti is None:
                    continue
                targets += 1
                travel = gate * 256 + phase
                z = 179 - (travel & 127)
                which = travel >> 7
                for j in range(3):
                    zz = z + j * 128
                    kk = scale(zz)
                    v = next((i for i, t in enumerate((17, 22, 28, 35, 41, 47, 52, 59)) if kk < t), 8)
                    side = which + j
                    world = 54 + (side & 4) + (9 if side & 2 else 0)
                    xx = px(world if side & 1 else -world, kk)
                    yy = py(58 + (7 if side & 2 else 0), kk)
                    mc, mm = object_at(33 + v, xx, yy)
                    mi = index(oam, mc)
                    if mi is None or not (tm & mm).any():
                        continue
                    overlaps += 1
                    near += zz < tz
                    far += zz >= tz
                    expected = mi < ti if zz < tz and enabled else ti < mi
                    if not expected:
                        raise AssertionError((frames, route['name'], phase, zz, tz, mi, ti))
                    if len(cases) < 20:
                        cases.append(dict(frame=frames, landmark_z=zz, target_z=tz, landmark_oam=mi, target_oam=ti, pixels=int((tm & mm).sum())))
    finally:
        g.stop(False)
    return dict(frames=frames, targets=targets, overlaps=overlaps, near=near, far=far)

class LandmarkOption(unittest.TestCase):

    def test_flag_does_not_duplicate_terrain_or_change_other_bytes(self):
        spec = routes.generate(613, world_seed=737)
        before = build.cartridge(spec)
        explicit = deepcopy(spec)
        for r in explicit['routes']:
            r['world']['occlusion'] = 0
        self.assertEqual(before, build.cartridge(explicit))
        on = deepcopy(explicit)
        on['routes'][0]['world']['occlusion'] = 1
        after = build.cartridge(on)
        diff = set(np.flatnonzero(np.frombuffer(before, 'u1') != np.frombuffer(after, 'u1')))
        self.assertEqual(diff - {334, 335}, {16664})
        shared = deepcopy(explicit['routes'][0])
        spec['routes'] = [deepcopy(shared) for _ in range(6)]
        for i, route in enumerate(spec['routes']):
            route['world']['occlusion'] = i & 1
        rom = build.cartridge(spec)
        self.assertEqual(len(set((rom[16661 + i * 256] for i in range(6)))), 1)
        self.assertEqual([rom[16664 + i * 256] for i in range(6)], [0, 1, 0, 1, 0, 1])
        self.assertEqual(len(rom), 512 * 1024)
        for bad in (-1, 2, True, '1'):
            with self.assertRaises(ValueError):
                world.check({'seed': 0, 'occlusion': bad}, 'Landscape')

    def test_live_occlusion_matches_world_depth(self):
        spec = routes.generate(142)
        for i, route in enumerate(spec['routes']):
            route['world'] = dict(seed=631, towers=3, landmarks='towers', shape=('hills', 'canyon', 'harbor')[i])
            for j, gate in enumerate(route['gates']):
                gate.update(x=(44, -44, 36, -36)[j % 4], height=46, bend=(-16, 16)[j % 2])
        off = build.cartridge(spec)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            replay.play(off, spec, folder)
            inputs = json.loads((folder / 'inputs.json').read_text())
        for flag in (0, 1, 255):
            rom = bytearray(off)
            for i in range(3):
                rom[16664 + i * 256] = flag
            rom[334:336] = bytes(2)
            rom[334:336] = (sum(rom) & 65535).to_bytes(2, 'big')
            build.validate(rom)
            coverage = _measure_depth_order(bytes(rom), spec, inputs, flag == 1)
            self.assertGreater(coverage['targets'], 1000)
            self.assertGreater(coverage['near'], 100)
            self.assertGreater(coverage['far'], 100)

    def test_level_weak_and_foreshortened_strong_bank_poses(self):
        # Level and weak banks retain their prior artwork. The strong bank
        # narrows the wing span while preserving the native atlas budget.
        expected = ('2b33f0079a2ea03b265055014db39bcc35baef7b759343ada58435a3465658be', 'be827a18fec17bceb64836ffaca360c8cdea95b7d590d46d681344cbc240c512', 'acf4250b1da2eb06634da13aa2c43de49b80c22f6893c55a2efb6a0f0fb8336f')
        for bank, digest in enumerate(expected):
            pixels = objects._jet(bank)
            self.assertEqual(sha256((pixels if bank == 0 else pixels[:, 8:]).tobytes()).hexdigest(), digest)
if __name__ == '__main__':
    unittest.main()
