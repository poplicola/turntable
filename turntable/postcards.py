"""Native 160 x 112 story pages, stored separately from walking terrain."""

import re

import numpy as np
from PIL import Image

from .world import WorldError

PIXELS = ".o+x"


def _strings(rows, width, height, alphabet):
    return (
        isinstance(rows, list)
        and len(rows) == height
        and all(isinstance(s, str) and len(s) == width and not set(s) - set(alphabet) for s in rows)
    )


def _patterns(card):
    unique = {}
    ids = np.zeros((28, 32), np.uint8)
    for z in range(14):
        for x in range(20):
            key = "".join(row[x * 8 : x * 8 + 8] for row in card["rows"][z * 8 : z * 8 + 8])
            index = unique.setdefault(key, len(unique))
            if index >= 240:
                raise WorldError("Postcard exceeds 240 distinct tiles. Repeat some 8 x 8 patterns.")
            ids[z, x] = index
    return unique, ids


def check(w):
    pages = w["postcards"]
    if "cinema" not in w or w["theme"] == "orbit":
        raise WorldError("Postcards need cinema on a meadow, frost or ember island")
    if not isinstance(pages, list) or not pages or len(pages) != len(w["story"].get("ending", [])):
        raise WorldError("Provide one postcard per story.ending page")
    for page in pages:
        if not isinstance(page, dict) or set(page) != {"rows", "tiles", "palettes"}:
            raise WorldError("Each postcard needs rows, tiles and palettes")
        colors = page["palettes"]
        if not isinstance(colors, list) or not 1 <= len(colors) <= 7:
            raise WorldError("Postcards accept one to seven palettes")
        for palette in colors:
            if (
                not isinstance(palette, list)
                or len(palette) != 4
                or not all(isinstance(c, str) and re.fullmatch("#[a-fA-F0-9]{6}", c) for c in palette)
            ):
                raise WorldError("Use four #RRGGBB colors per postcard palette")
        if not _strings(page["tiles"], 20, 14, "0123456"[: len(colors)]):
            raise WorldError("Postcard tiles need 14 rows of 20 palette indices")
        if not _strings(page["rows"], 160, 112, PIXELS):
            raise WorldError("Postcard rows need 112 lines of 160 pixels using .o+x")
        _patterns(page)


def read_png(path):
    """Group exact 8 x 8 palettes after conversion to GBC color precision."""
    with Image.open(path) as im:
        if im.format != "PNG" or im.size != (160, 112):
            raise WorldError(f"{path.name} must be a 160 x 112 PNG")
        pixels = np.asarray(im.convert("RGBA"))
    if pixels[:, :, 3].min() < 255:
        raise WorldError("Postcards must be opaque")
    rgb = (pixels[:, :, :3] & 248).reshape(14, 8, 20, 8, 3).transpose(0, 2, 1, 3, 4)
    blocks = [[tuple(map(bytes, a.reshape(-1, 3))) for a in row] for row in rgb]
    groups = []
    for z, row in enumerate(blocks):
        for x, block in enumerate(row):
            group = frozenset(block)
            if len(group) > 4:
                raise WorldError(f"{path.name} tile ({x},{z}) uses {len(group)} colors. Limit is 4")
            if group not in groups:
                groups.append(group)
    palettes = []
    for group in sorted(groups, key=len, reverse=True):
        choices = [
            (len(group - palette), i)
            for i, palette in enumerate(palettes)
            if len(group | palette) <= 4
        ]
        if choices:
            palettes[min(choices)[1]] |= group
        else:
            palettes.append(group)
    if len(palettes) > 7:
        raise WorldError(f"{path.name} packed to {len(palettes)} palettes. Simplify to seven")
    ordered = [sorted(p, key=lambda c: (sum(c), c)) for p in palettes]
    tiles, rows = [], []
    for row in blocks:
        ids = [next(i for i, p in enumerate(palettes) if p.issuperset(b)) for b in row]
        tiles.append("".join(map(str, ids)))
        scans = ["".join(PIXELS[ordered[i].index(c)] for c in b) for i, b in zip(ids, row)]
        rows.extend("".join(b[j : j + 8] for b in scans) for j in range(0, 64, 8))
    colors = [["#" + c.hex() for c in p] + ["#000000"] * (4 - len(p)) for p in ordered]
    page = {"palettes": colors, "tiles": tiles, "rows": rows}
    _patterns(page)
    return page


def verify_lcd(w, page, screen):
    """Compare against the author's indexed pixels, independently of the packer."""
    card = w["postcards"][page]
    palettes = np.array(
        [[list(bytes.fromhex(c[1:])) for c in p] for p in card["palettes"]], dtype=np.uint8
    )
    table = np.array([list(row) for row in card["tiles"]], dtype=np.uint8)
    pixels = np.array([[PIXELS.index(c) for c in row] for row in card["rows"]])
    expected = palettes[table.repeat(8, axis=0).repeat(8, axis=1), pixels] & 248
    if not np.array_equal(np.asarray(screen)[:112, :, :3], expected):
        raise RuntimeError(f"Postcard {page + 1} differs from the authored pixels on the LCD")


def banks(w):
    """Leave viewpoint, director and license banks untouched for every lens count."""
    from .cartridge import bank_data

    for index, card in enumerate(w.get("postcards", [])):
        unique, ids = _patterns(card)
        patterns = [[PIXELS.index(c) for c in block] for block in unique]
        attrs = np.zeros_like(ids)
        attrs[:14, :20] = [list(r) for r in card["tiles"]]
        colors = [list(bytes.fromhex(c[1:])) for palette in card["palettes"] for c in palette]
        colors += [[0, 0, 0]] * (28 - len(colors))
        data = bank_data(index + 1, patterns, ids, attrs, np.zeros((225, 2)), colors)
        yield (250 if w["views"] == 64 else 122) + index, data + bytes(225)
