"""Build an offline, source-addressed viewer from a Turntable Islands ROM."""

import base64, json
from pathlib import Path
from islands import B, FINE_BANKS, cropped_sky, upper_counts, verify_header
from bank import DIRECT_ANCHORS, GROUND_ANCHORS, INLINE_ANCHORS


def extract(rom):
    verify_header(rom)
    banks = len(rom) // B
    tag = rom.index(b"TTRUN128", 0, B)
    count = rom[tag + 9]
    if not 1 <= count <= (2 if banks == 128 else 5):
        raise ValueError("Invalid island count")
    atlas = rom.index(b"TTATLAS0", (banks - 6) * B, (banks - 5) * B) + 8
    modes = rom[atlas + 180] + 1
    if modes > 3:
        raise ValueError("Unknown voyage")
    maps = []
    for i in range(count):
        base = (1 + i * 47) * B
        upper = upper_counts(rom, base) if count == 1 else (32, 32)
        span = FINE_BANKS if upper != (32, 32) else 47
        day = (banks - 3) * B + i * 2048
        night = (banks - 1) * B + (i + 1) * 2048
        if rom[day : day + 8] != b"TTABLE03":
            raise ValueError("Unknown map format")
        title = rom[day + 16 : day + 33].split(b"\0")[0].decode("ascii")
        palettes = [day + 1506, night + 1506, day + 1812][:modes]
        anchor = rom[day + 13]
        layout = rom[day + 1505]
        if layout > 2:
            raise ValueError("Unknown ground anchor layout")
        limit = (INLINE_ANCHORS, DIRECT_ANCHORS, GROUND_ANCHORS)[layout]
        if anchor >= 225 or rom[day + 1280 + anchor] >= limit:
            raise ValueError("Missing start cell")
        journeys = []
        for mode, rec in enumerate([day, night, day][:modes]):
            n = rom[rec + 1795] if mode == 2 else rom[rec + 15]
            start = rec + (1797 if mode == 2 else 33)
            if not 1 <= n <= 5:
                raise ValueError("Unexpected number of goals")
            cells = [rom[rec + 13], *rom[start : start + n], rom[rec + 14]]
            if any(cell >= 225 for cell in cells):
                raise ValueError("Invalid campaign position")
            journeys.append(
                dict(
                    cells=cells,
                    terrain=rom[rec + 1570 : rec + 1795].decode("ascii"),
                    directions=list(rom[rec + 1807 : rec + 1807 + n])
                    if mode == 2
                    else [],
                )
            )
        maps.append(
            dict(
                title=title,
                base=base,
                upper_views=upper,
                cropped_sky=cropped_sky(rom, base),
                banks=span,
                anchor=anchor,
                compact=rom[day + 1280 + anchor],
                tracks=layout == 2,
                inks=[list(rom[p : p + 64]) for p in palettes],
                offsets=palettes,
                lookup=list(rom[day + 1280 : day + 1505]),
                journeys=journeys,
                data=base64.b64encode(rom[base : base + span * B]).decode(),
            )
        )
    return dict(maps=maps, size=banks // 64)


def write(path, out=None):
    if path.stat().st_size not in (128 * B, 256 * B):
        raise ValueError("Choose a Turntable Islands ROM")
    data = extract(path.read_bytes())
    template = Path(__file__).with_name("inspector.html").read_text()
    body = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    result = out or path.with_name("Inspector.html")
    with result.open("x", encoding="utf-8") as f:
        f.write(template.replace("/*ROM*/", body))
    return result
