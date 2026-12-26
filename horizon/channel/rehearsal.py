"""Record unmodified CGB score code in an isolated PyBoy session."""

from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zlib

from .link import checksums

HERE = Path(__file__).resolve().parent
PLAYER = HERE / "player.json"
SOURCE = (HERE / "rehearsal.c", HERE.parent / "runtime/score.h")
OFFSET = 0x6000


def signature():
    return sha256(b"".join(f.read_bytes() for f in SOURCE)).hexdigest()


def relink(gbdk, out):
    """Rebuild the two in-memory fixtures with GBDK, never a shipping cartridge."""
    result = {"source": signature()}
    lcc = (gbdk / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")).resolve()
    with TemporaryDirectory() as folder:
        base = Path(folder)
        for file in SOURCE:
            (base / file.name).write_bytes(file.read_bytes())
        for kind in ("ordinary", "race"):
            flags = ["-DSCORE_RACE"] if kind == "race" else []
            subprocess.run(
                [str(lcc), "-Wm-yC", "-Wm-ynTTSOUND", *flags, "-o", "test.gbc", "rehearsal.c"],
                cwd=base,
                check=True,
            )
            data = (base / "test.gbc").read_bytes()
            if len(data) != 32768 or data[OFFSET:OFFSET + 8] != b"TTSTUDIO":
                raise RuntimeError("Rehearsal layout changed")
            result[kind] = b64encode(zlib.compress(data, 9)).decode()
    with out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream)


def arrangements(track, race, mode=None):
    """Clip name, duration in frames, mix, isolated cue."""
    if track[0] & 1:
        yield "title", 16 * track[1], 0, 0
        yield "run", 32 * track[1], 1, 0
        yield "rush", 16 * track[1], 2, 0
        if not race:
            yield "duel", 16 * track[1], 3, 0
        if not track[3] & 16:
            for name in ("repeat", "bridge", "fill"):
                yield name, 16 * track[1], 1, 0
        yield "win", 90, 5, 0
        yield "ending", 132 if race else 243, 8, 0
    if track[0] & 2:
        # A missed ring and a blocked move both trigger BUZZ on the
        # cartridge, including its noise hit. Keep the editable cue names.
        hurt = 14 if mode in ("flightway", "depths") else 3
        for name, cue in (("pickup", 2), ("hurt", hurt), ("clear", 4)):
            yield name, 78, 1, cue
        if mode == "flightway":
            for name, cue in (("start", 1), ("boost", 12), ("brake", 8), ("loss", 5)):
                yield name, 78, 1, cue
        if mode == "depths":
            for name, cue in (("start", 1), ("turn", 6), ("step", 15), ("briar", 11), ("lamp", 13)):
                yield name, 78, 1, cue


def fixture(track, race, *, mode=None):
    if len(track) != 128:
        raise ValueError("Expected one 128-byte arrangement")
    player = json.loads(PLAYER.read_text())
    if player["source"] != signature():
        raise ValueError("Relink the rehearsal player after changing score.h")
    rom = bytearray(zlib.decompress(b64decode(player["race" if race else "ordinary"])))
    rom[OFFSET:OFFSET + 128] = track
    takes = list(arrangements(track, race, mode))
    for i, (name, duration, mix, cue) in enumerate(takes):
        at = OFFSET + 128 + i * 5
        beat = {"repeat": 64, "bridge": 128, "fill": 192}.get(name, 0)
        rom[at:at + 5] = duration.to_bytes(2, "little") + bytes([mix, cue, beat])
    checksums(rom)
    return bytes(rom), takes


def record(track, race, out, *, mode=None, activity=None):
    import numpy as np
    from pyboy import PyBoy
    from soundcheck import audio_frame, downsample, waveform

    rom, takes = fixture(track, race, mode=mode)
    if not takes:
        return {}
    gb = PyBoy(BytesIO(rom), window="null", sound_emulated=True, sound_sample_rate=48000)
    gb.set_emulation_speed(0)
    try:
        frames = [[] for _ in takes]
        voices = [[] for _ in takes]
        for _ in range(240 + sum(item[1] for item in takes)):
            gb.tick(1, False, True)
            position = gb.memory[0xc560]
            if position == 255:
                break
            if 1 <= position <= len(takes):
                frames[position - 1].append(downsample(audio_frame(gb)[:, 0]))
                if activity is not None:
                    voices[position - 1].append("0123456789abcdef"[gb.memory[0xFF26] & 15])
        else:
            raise RuntimeError("The score player didn't finish")
    finally:
        gb.stop(False)
    out.mkdir()
    clips = {}
    for (name, duration, _, _), clip, channels in zip(takes, frames, voices, strict=True):
        if len(clip) != duration:
            raise RuntimeError(f"{name} played for {len(clip)} frames, expected {duration}")
        file = out / (name + ".wav")
        waveform(np.concatenate(clip), file)
        clips[name] = file.name
        if activity is not None:
            activity[name] = "".join(channels)
    return clips


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("gbdk", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    relink(args.gbdk, args.out)
