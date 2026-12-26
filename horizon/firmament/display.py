"""Cross-check the actual LCD against the cartridge's patterns and raster tables."""

import numpy as np


def _tiles(blob, height=8):
    bits = np.unpackbits(np.frombuffer(blob, np.uint8)).reshape(-1, height, 2, 8)
    return bits[:, :, 0] + bits[:, :, 1] * 2


def _colors(blob):
    words = np.frombuffer(blob, "<u2")[:, None]
    return (((words >> [0, 5, 10]) & 31) << 3).astype(np.uint8)


def _map(library, codes, attrs):
    """Expand a 32-column signed BG tilemap. Decode each reflection separately."""
    ids = np.frombuffer(codes, np.uint8) ^ 128
    a = np.frombuffer(attrs, np.uint8)
    cells = library[ids]
    mx, my = a & 32 != 0, a & 64 != 0
    cells[mx] = cells[mx, :, ::-1]
    cells[my] = cells[my, ::-1]
    cells += (a[:, None, None] & 7) * 4
    return cells.reshape(-1, 32, 8, 8).transpose(0, 2, 1, 3).reshape(-1, 256)


class Display:
    """Sample the front page before advancing the CPU by a frame.

    PyBoy returns the completed picture after VBlank. Its active page will
    have changed by then. The game builds the raster table in regular RAM.
    The LCD changes SCX and SCY in HBlank to follow that table.
    """

    def __init__(self, rom):
        self.rom = rom
        self.sky = np.zeros((256, 256), np.uint8)
        atlas = _tiles(rom[0x9000:0x9D20])
        attrs = rom[0x9F20:0xA020]
        self.sky[:64] = _map(atlas, rom[0x9D20:0x9E20], attrs)
        self.sky[176:240] = _map(atlas, rom[0x9E20:0x9F20], attrs)
        self.sprites = _tiles(rom[0x6800:0x7800], 16)
        self.font = _tiles(rom[0x6500:0x67E0])
        self.inks = {}
        for j in range(3):
            bg = 0x4700 + 64 * j
            obj = 0x4040 + 32 * j
            self.inks[j] = _colors(rom[bg : bg + 64] + rom[0x64C0:0x64E8] + rom[obj : obj + 24])
        self.routes = []
        self.ridges = {}
        self.stamps = {}
        self.shown = -1
        for i in range(rom[0x4010]):
            at = 0x4100 + i * 256
            bank = rom[at + 21]
            self.routes.append(bank or rom[at + 19])
            if bank:
                off = (bank + 8) * 16384 + 0x3800
                self.ridges[bank] = self.ridge(rom[off : off + 1024])
                self.stamps[bank] = _tiles(rom[off + 1120 : off + 1504], 16)
                p = off + 1024
                self.inks[bank] = _colors(rom[p : p + 64] + rom[0x64C0:0x64E8] + rom[p + 64 : p + 88])
        if self.ridges:
            self.ridges[0] = self.ridge(rom[0x9920:0x9D20])
            self.front = [-1] * 4
        self.floor = {}
        self.pages = {}
        self.addresses = []
        for k in range(512):
            b, hi, lo = rom[0x7800 + 3 * k : 0x7803 + 3 * k]
            off = b * 16384 + (hi - 64) * 256 + lo
            self.addresses.append(off)
            self.pages.setdefault(rom[off + 64 : off + 96], []).append(k)
        self.x = np.arange(160, dtype=np.uint8)
        self.y = np.arange(128, dtype=np.uint8)
        self.logo = False
        self.checked = 0
        self.peak = self.load = 0

    @staticmethod
    def ridge(blob):
        return _tiles(blob).reshape(4, 2, 8, 8, 8).transpose(0, 1, 3, 2, 4).reshape(4, 16, 64) + 8

    def terrain(self, m):
        if self.ridges:
            # The active course can change a frame before it reaches the LCD.
            # Recompose each horizon slice as its map enters the front page.
            light = self.routes[m[0xC560]]
            strip = m[0xC561]
            for col, bank in enumerate(m[0xC562:0xC566]):
                if self.front[col] != bank:
                    self.front[col] = bank
                    x = 64 * col
                    data = self.ridges[bank][col]
                    self.sky[48:64, x : x + 64] = data
                    self.sky[224:240, x : x + 64] = data
            if light >= 3:
                k = (light, strip)
                pos = (light + strip // 18) * 16384 + (strip % 18) * 896
            else:
                k = (0, 192, 352)[light] + strip
                pos = self.addresses[k]
        else:
            k = self.stock(m)
            pos = self.addresses[k]
            light = 0 if k < 192 else 1 if k < 352 else 2
        if k not in self.floor:
            blob = self.rom[pos : pos + 896]
            library = _tiles(self.rom[0x8000:0x8F00] + blob[640:])
            self.floor[k] = _map(library, blob[:320], blob[320:640])
        self.sky[64:144] = self.floor[k]
        return light

    def stock(self, m):
        # One row normally identifies a unique map. If two banks contain
        # the same row, inspect all ten rows of codes and attributes.
        row = bytes(m[0, 0x9940:0x9960])
        indices = self.pages.get(row)
        if not indices:
            raise RuntimeError("Transfer left an unknown terrain row in the live tilemap")
        k = indices[0]
        if len(indices) > 1:
            front = bytes(m[0, 0x9900:0x9A40]) + bytes(m[1, 0x9900:0x9A40])
            for k in indices:
                pos = self.addresses[k]
                if front == self.rom[pos : pos + 640]:
                    break
            else:
                raise RuntimeError("Unknown terrain map")
        return k

    def predict(self, m):
        if not self.logo:
            if self.ridges:
                # The live object cells may already contain a foreground stamp.
                self.stamps[0] = _tiles(bytes(m[0xC900:0xCA80]), 16)
            else:
                self.sprites[118:] = _tiles(bytes(m[1, 0x86C0:0x8800]), 16)
            self.logo = True
        if self.ridges and m[0xC566] != self.shown:
            self.shown = m[0xC566]
            self.sprites[116:] = self.stamps[self.shown]
        active = m[0xC51B] << 8
        if active not in (0xC600, 0xC700):
            raise RuntimeError("Unknown scroll page")
        scroll = np.asarray(m[active : active + 256], np.uint8)
        top = m[0xFF4A]
        if top not in (104, 112, 128):
            raise RuntimeError("Unexpected HUD position")
        light = self.terrain(m)
        x = self.x[None, :] + scroll[:top, None]
        y = self.y[:top] + scroll[128 : 128 + top]
        expected = np.empty((144, 160), np.uint8)
        expected[:top] = self.sky[y[:, None], x]
        stop = 0x9C00 + 4 * (144 - top)
        ids = np.asarray(m[0, 0x9C00:stop], np.uint8).reshape(-1, 32)[:, :20] - 82
        if ids.max() >= 46:
            raise RuntimeError("Invalid flight instrument glyph")
        expected[top:] = self.font[ids].transpose(0, 2, 1, 3).reshape(-1, 160) + 28
        # CGB OAM ordering. The instrument strip has priority over objects.
        spans = np.zeros(144, np.uint8)
        for sy, sx, tile, a in np.asarray(m[0xFE00:0xFEA0]).reshape(40, 4)[::-1]:
            if not sy or sy >= 160:
                continue
            first = max(0, sy - 16)
            spans[first:sy] += 1
            last = min(top, sy)
            left, right = max(0, sx - 8), min(160, sx)
            if first >= last or left >= right:
                continue
            sprite = self.sprites[(64 if a & 8 else 0) + tile // 2]
            if a & 32:
                sprite = sprite[:, ::-1]
            if a & 64:
                sprite = sprite[::-1]
            image = sprite[first + 16 - sy : last + 16 - sy, left + 8 - sx : right + 8 - sx]
            area = expected[first:last, left:right]
            np.copyto(area, image + 32 + 4 * int(a & 7), where=image != 0)
        self.load = int(spans.max())
        self.peak = max(self.peak, self.load)
        if self.peak > 10:
            raise RuntimeError("More than ten objects on one scanline")
        return self.inks[light][expected]

    def check(self, expected, observed, frame):
        observed = observed[:, :, :3] & 248
        if not np.array_equal(expected, observed):
            mismatch = np.any(expected != observed, axis=2)
            y, x = np.argwhere(mismatch)[0]
            raise RuntimeError(
                f"Frame {frame} differs at {int(mismatch.sum())} pixels, first at ({x}, {y})"
            )
        self.checked += 1
