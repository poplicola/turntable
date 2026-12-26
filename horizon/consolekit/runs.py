"""A portable run contains a ROM fingerprint and one controller byte per frame."""

from base64 import b64decode, b64encode
import hashlib
from pathlib import Path

KEYS = ("a", "b", "select", "start", "right", "left", "up", "down")
MAX = 300000


def from_buttons(events):
    bits = bytearray()
    if not isinstance(events, list):
        raise ValueError("Expected a list of button presses")
    for row in events:
        if not isinstance(row, dict) or not isinstance(row.get("buttons"), str):
            raise ValueError("Each action needs buttons")
        n = row.get("frames")
        if type(n) is not int or not 1 <= n <= MAX - len(bits):
            raise ValueError("Invalid frame count in run")
        mask = 0
        for key in row["buttons"].split():
            if key not in KEYS:
                raise ValueError("Unknown button: " + key)
            mask |= 1 << KEYS.index(key)
        bits.extend(bytes([mask]) * n)
    return bytes(bits)


def export(image, run):
    if not isinstance(run, dict) or run.get("format") != "Turntable Run 1":
        raise ValueError("Choose a Turntable Run 1 recording")
    if run.get("sha256") != hashlib.sha256(image).hexdigest():
        raise ValueError("The run needs its original cartridge")
    if not isinstance(run.get("buttons"), str) or len(run["buttons"]) > 400000:
        raise ValueError("Invalid button data")
    raw = b64decode(run["buttons"], validate=True)
    if type(run.get("frames")) is not int or not 10 <= len(raw) == run["frames"] <= MAX:
        raise ValueError("Invalid run length")
    return raw


def opening(image):
    """Record the cartridge's own opening, including the full landing.

    A projection change can span multiple display frames. Count to the
    actual handoff, not the nominal number of entries in the shot list.
    """
    bank = 16384
    if len(image) not in (128 * bank, 256 * bank) or b"TTRUN128" not in image[:bank]:
        return None
    start = image.find(b"TTFILM01", len(image) - 2 * bank, len(image) - bank)
    if start < 0:
        return None
    ticks = int.from_bytes(image[start + 10 : start + 12], "little")
    if not 0 < ticks <= (6144 - 237) // 3:
        return None

    from io import BytesIO
    from pyboy import PyBoy

    gb = PyBoy(BytesIO(image), window="null", sound_emulated=True)
    try:
        gb.set_emulation_speed(0)
        gb.tick(205, False)
        gb.button("start", 4)
        gb.tick(4, False)
        if gb.memory[0xC500] != 4:  # OPENING
            return None
        for n in range(1, 3 * ticks + 121):
            gb.tick(1, False)
            if gb.memory[0xC500] == 1:  # PLAY. Leave a moment for the HUD.
                return (
                    bytes(205) + bytes([1 << KEYS.index("start")]) * 4 + bytes(n + 32)
                )
    finally:
        gb.stop(save=False)
    return None


def encode(rom, image, run):
    from cartcheck import identify, plan, read

    if run == "opening":
        if identify(image)[0] != "Islands" or not (bits := opening(image)):
            raise ValueError("Choose an island with an opening camera sequence")
    elif run in ("auto", "alternate"):
        family, count, *_ = identify(image)
        if (
            run == "alternate"
            and not (rom.parent / "replay" / "alternate" / "inputs.json").is_file()
        ):
            raise ValueError("No alternate route in this build")
        events, _ = plan(
            rom.parent,
            family,
            hashlib.sha256(image).hexdigest(),
            count,
            False,
            run == "alternate",
        )
        bits = from_buttons(events)
    else:
        bits = export(image, read(Path(run)))
    if len(bits) < 10:
        raise ValueError("Not enough frames for a run")
    return b64encode(bits).decode("ascii")
