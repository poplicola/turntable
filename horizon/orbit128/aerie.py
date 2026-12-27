"""Aerie, a sunset over a chain of floating keeps."""

from functools import lru_cache

import numpy as np

from .render import _DEEP, _INK, _LIGHT, _PATH, _ROCK, _SURF, _WATER

# Each strip wraps through a complete revolution. The sun travels 256
# pixels, the distant range 512 and the near islands 768. The range moves
# by exactly one tile every two views, reusing patterns while turning.
_KEEP = """
                oooo
                oo
                .
               .o.
               .o.
       .      ..oo.       .
      .o.    .....o.      .
      .o.     ooooo      .o.
     .oo..    .o..o     .oo.
     ..... .  .o..o  . ......
      ooo..........o... oooo
      .o..oo..o..o..oo...o..
    . .o...o.....o.......o.. .
   .o.........oo.....o......oo.
..o......o....oo........o.........
"""

_CLIFF = """
  ooo.......o...........oo..o...
.................................o
 ...::................::.........
   .::.:...:...:..:...::...:...
   .::.:...:...:..:...::.. :..
    .: . ..:...:..:.. .:.  ..
        . .:...:..:.  ..
           . ..:...
             ..:. .
              ..
"""

_CLOUD = """
         ****
      *******   **
  ** ***************
***********************
"""

_MOUNT = """
                     *
                    ***
                  **%**
                 **%%***
                **%%%*%**
               **%%%%%%%*    %
              *%%%%%%%%%%%  %%%
      *      *%%%%%%%%%%%%%%%%%*
     ***   %%%%%%%%%%%%%%%%%%%%%%%
   ***%%*%%%%%%%%%%%%%%%%%%%%%%%%%%
  **%%%%%*%%%%%%%%%%%%%%%%%%%%%%%%%%%%
 *%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
"""


# Dark outlines, violet shade, rose peaks, warm windows and white stone.
@lru_cache(maxsize=2)
def _aerie_layers(vista=False):
    sky = np.full((76, 256), _DEEP, np.uint8)
    peaks = np.full((76, 128), 255, np.uint8)
    town = np.full((76, 128), 255, np.uint8)

    def stamp(layer, x, y, art):
        for j, row in enumerate(art.strip("\n").splitlines()):
            for i, mark in enumerate(row):
                if mark != " ":
                    layer[y + j, (x + i) % layer.shape[1]] = {
                        ".": _INK,
                        ":": _DEEP,
                        "%": _ROCK,
                        "o": _PATH,
                        "*": _LIGHT,
                    }[mark]

    sky[22:40] = _ROCK
    sky[40:] = _PATH
    for x in range(0, 256, 64):
        sky[7 + x % 13, x + 5] = _LIGHT
        sky[17 + x % 7, x + 19] = _LIGHT
    y, x = np.ogrid[:76, :256]
    if vista:
        # The disc fills two rows of tiles. Its halves mirror each other
        # at every bearing. Keep clouds out of its strip.
        sky[(x - 87.5) ** 2 + (y - 31.5) ** 2 <= 64] = _LIGHT
        for x, y in ((8, 28), (40, 36), (112, 28), (152, 36), (192, 28), (224, 36)):
            stamp(sky, x, y, _CLOUD)
    else:
        sky[(x - 117) ** 2 + (y - 44) ** 2 <= 121] = _LIGHT
        for x, y in ((18, 32), (77, 36), (103, 26)):
            stamp(peaks, x, y, _CLOUD)
    stamp(peaks, 122, 41, _MOUNT)
    stamp(peaks, 59, 43, _MOUNT)
    for x in range(128):
        h = max(
            9 - abs(x - 4) // 2,
            6 - abs(x - 87) // 3,
            4 - abs(x - 43) // 3,
            8 - abs(x - 66) // 2,
            2,
        )
        peaks[56 - h : 61, x] = _ROCK
        near = max(
            12 - abs(x - 28) // 2,
            7 - abs(x - 47) // 3,
            10 - abs(x - 88) // 2,
            9 - abs(x - 101),
            3,
        )
        peaks[64 - near : 67, x] = _DEEP
        peaks[67:, x] = _WATER
        if x % 32 < 20:
            peaks[65, x] = _SURF
        if x % 16 < 9:
            peaks[66, x] = _WATER
        if x % 32 < 11:
            peaks[69, x] = _DEEP
    stamp(peaks, 94, 32, "::   ::     : :\n  : :        :\n   :")
    stamp(peaks, 84, 29, ": :\n :")
    x, y = 48, 46
    stamp(town, x, 31, _KEEP)
    stamp(town, x, y, _CLIFF)
    for k in range(y + 1, 66):
        town[k, x + 5 : x + 9] = [_SURF, _LIGHT, _SURF, _WATER]
        if k % 4 < 2:
            town[k, x + 6] = _SURF
    for k, r in enumerate((1, 3, 6, 9, 4)):
        town[62 + k, x + 7 - r : x + 7 + r] = _SURF if k != 2 else _LIGHT
    return sky, peaks, town


@lru_cache(maxsize=8)
def _swells(band):
    # Repeated swells grow longer towards the viewer.
    pixels = np.full((224, 256), _WATER, np.uint8)
    for y in range(80, 224, 8):
        phase = (y * 13 // 8) % 11
        length = 1 + (y - 80) // 36
        for u in range(0, 256, 8):
            seed = (u // 8 + band + phase * phase + phase // 2) % 8
            if seed == 0:
                pixels[y, u + 1 : u + 3 + length] = _DEEP
                pixels[y + 1, u : u + length] = _SURF
            elif seed == 3:
                pixels[y + 5, u + 2 : u + 3 + length] = _DEEP
    return pixels


def panorama(shift, lift, layers=None, *, vista=False):
    # Shift one whole tile per ground view. Every depth now advances
    # every angle (2, 4, 6 and 8 pixels at 128 views).
    pixels = _swells((-shift // 4) % 8).copy()
    x = np.arange(256)
    dest = pixels[: 76 - lift]
    # Compress the sky towards the horizon as the lens pulls back.
    y = np.arange(76 - lift)
    row = np.maximum(0, y + lift - np.maximum(0, 64 - y) * lift // 16)
    horizon = _aerie_layers(vista) if layers is None else layers
    for layer, offset in zip(horizon, (shift // 2, shift, 3 * shift // 2)):
        # Wrap whole scanlines, then pick the projected rows once. The
        # far and near strips can have different repeat periods.
        width = layer.shape[1]
        left = -offset % width
        strip = np.tile(layer, (1, (left + 255) // width + 1))
        lit = strip[row, left : left + 256]
        np.copyto(dest, lit, where=lit != 255)
    # A broken taper of light follows the sun on the water.
    for k, w in (
        (0, 8),
        (2, 7),
        (3, 4),
        (5, 8),
        (8, 5),
        (11, 3),
        (15, 4),
        (20, 3),
        (24, 2),
        (31, 2),
    ):
        if layers is not None and k < 9:
            continue
        i = (x - shift // 2 - (88 if vista else 117) + 128 + k * 7 % 9 - 4) % 256 - 128
        pixels[67 + k - lift, abs(i) < w] = _LIGHT if k < 12 else _SURF
    return pixels
