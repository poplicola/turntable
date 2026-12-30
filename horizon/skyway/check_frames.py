"""Compare every mGBA flight frame with its compiled CGB background."""

import json
import re
import sys
from pathlib import Path

import numpy as np
from inspect_pages import view
from PIL import Image

folder = Path(sys.argv[1])
frames = np.memmap(folder / "demo.rgba", "u1", "r").reshape(-1, 144, 160, 4)
rom = (folder / "Wind Atlas.gbc").read_bytes()
pages = (folder / "views.bin").read_bytes()
assert pages[64:] == rom[2097152 : 2097152 + len(pages) - 64]
assert rom[333] == (-sum(rom[308:333]) - 25) & 255
assert int.from_bytes(rom[334:336], "big") == (sum(rom[:334]) + sum(rom[336:])) & 65535
colors = bytes(
    int(x) for x in re.search(r"inks\[\]=\{([^}]*)\}", (folder / "route.h").read_text())[1].split(",")
)
inks = np.frombuffer(colors, "<u2").reshape(-1, 4)[:, 1:].ravel()
objects = np.zeros(32768, dtype=bool)
objects[inks] = True
route = json.loads((folder / "path.json").read_text())
n = route["keys"][-1][0]
active = json.loads((folder / "Demo.json").read_text()).get("branches", [])
order = list(range(n))
ptr = n
for start, end, *_ in route.get("choices", []):
    if start in active:
        order[start:end] = range(ptr, ptr + end - start)
    ptr += end - start
assert 64 + ptr * 4096 == len(pages)
first = 158 if route.get("lessons") else 157
peak = bad = 0
for i, index in enumerate(order):
    image = view(pages[64 + index * 4096 : 64 + (index + 1) * 4096], pages[:64])
    for j in (first + i * 2, first + 1 + i * 2):
        rgb = frames[j, :, :, :3] & 248
        changed = rgb[np.any(image != rgb, axis=2)].astype(int)
        peak = max(peak, len(changed))
        mask = objects[(changed >> 3) @ [1, 32, 1024]]
        if not mask.all():
            if bad < 4:
                print("Differences at", i, j, len(changed), np.sum(~mask))
            bad += 1
print("Flight views", n, "unexpected frames", bad, "max overlay pixels", peak)
Image.fromarray(frames[-1, :, :, :3]).save(folder / "mgfinish.png")
assert not bad and peak <= 40 * 64
