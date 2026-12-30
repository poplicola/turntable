"""Compile steady stick motions from the authored crossings. Both emulators
receive the same cartridge and the same four-direction button samples."""

import base64
import hashlib
import json
import sys
from pathlib import Path


def route(folder):
    data = json.loads((folder / "path.json").read_text())
    rom = (folder / "Wind Atlas.gbc").read_bytes()
    count = data["keys"][-1][0]
    tape = bytearray(260 + 2 * count)
    # This route uses the original three-pixel steering speed.
    tape[156:163] = bytes([8]) * 7
    wave = (
        0,
        3,
        6,
        9,
        11,
        13,
        15,
        16,
        16,
        16,
        15,
        13,
        11,
        9,
        6,
        3,
        0,
        -3,
        -6,
        -9,
        -11,
        -13,
        -15,
        -16,
        -16,
        -16,
        -15,
        -13,
        -11,
        -9,
        -6,
        -3,
    )
    axis = [0, 0]
    branches = data.get("choices", []) if data.get("lessons") else []
    destinations = {}
    for start, _, _, gate, x, y in branches:
        at = 158 + 2 * (start - 22)
        tape[at:at+6] = bytes(key | 2 for key in tape[at:at+6])
        destinations[gate] = (x, y, 0)
    for number, (at, x, y, drift) in enumerate(data["gates"], 1):
        x, y, drift = destinations.get(number, (x, y, drift))
        for i, dest in enumerate((x + (wave[at // 2 % 32] * drift >> 4), y)):
            delta = round((dest - axis[i]) / 3)
            if not delta:
                continue
            axis[i] += delta * 3
            length = 2 * (abs(delta) + 1)
            end = 158 + 2 * (at - 6 - i * 3)
            for k in range(end - length, end):
                tape[k] |= ((16, 128) if delta > 0 else (32, 64))[i]
    return {
        "format": "Turntable Run 1",
        "frames": len(tape),
        "branches": [x[0] for x in branches],
        "sha256": hashlib.sha256(rom).hexdigest(),
        "buttons": base64.b64encode(tape).decode(),
    }


if __name__ == "__main__":
    out = Path(sys.argv[1])
    (out / "Demo.json").write_text(json.dumps(route(out)) + "\n")
