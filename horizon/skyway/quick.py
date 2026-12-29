import sys
from io import BytesIO
from pathlib import Path

from pyboy import PyBoy

p = Path(sys.argv[1])
rom = p / "Wind Atlas.gbc"
g = PyBoy(str(rom), window="null", ram_file=BytesIO(bytes(8192)), sound_emulated=False)
g.set_emulation_speed(0)
try:
    for i, s in enumerate(sys.argv[2:]):
        n, *keys = s.split(".")
        for k in keys:
            g.button_press(k)
        g.tick(int(n), True)
        for k in keys:
            g.button_release(k)
        m = g.memory
        g.screen.image.save(p / f"q{i}.png")
        print(
            g.frame_count,
            hex(g.register_file.PC),
            hex(m[0xFF40]),
            m[0xC300:0xC30B],
            m[0xC310:0xC31A],
            m[0xC500:0xC504],
        )
finally:
    g.stop(False)
