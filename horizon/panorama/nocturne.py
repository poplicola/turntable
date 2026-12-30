"""Mothlight's original score. One column is an eighth note, . lets a note decay."""

# Each bar pairs a pulse melody with a quieter wave part. Lowercase attacks
# are ghosts. ! marks a longer accent. Leave space for channel 1's calls.
NIGHT = """
A4! . E5 D5 . . a4 .   | D3 . . . A3 . . .
. F5 . . E5 C5 . a4    | F3 . . . . . C4 .
B4 . D5 . . A4 . .     | G3 . . D4 . . . .
. . G4 A4 . e4 . .     | E3 . . . A3 . . .
A4 . E5 D5 . a4 C5 .   | D3 . . . . . A3 .
. G5 . F5 . . d5 .     | Bb2 . . . F3 . . .
E5 . . c5 D5 . . G4    | C3 . G3 . . . E3 .
A4! . . . . . e5 .     | A2 . . . E3 . . .
. D5 . . A5 . g5 F5    | Bb2 . . . F3 . . .
. . E5 . . G5 . c5     | C3 . . G3 . . . .
D5! . . a4 . . d5 .    | A2 . . . E3 . . .
F5 . E5 . D5 . . .     | D3 . . . A3 . . .
. b4 D5 . . A4 . g4    | G3 . . D4 . . . .
E4 . . . D4 . e4 .     | C3 . G3 . . . . .
F4 . C5 . . A4 . .     | F3 . . . . . C4 .
. E5 . . . d5 . e5     | A2 . . . E3 . . .
"""
SECOND = """
A4 . eb5 D5 . . F4 .   | D3 . A3 . . D3 . .
. a4 . Bb4 . A4 . .    | Bb2 . F3 . . . A3 .
G4 . D5 . . eb5 . Bb4  | G2 . . . D3 . . .
. . A4 E4 . . db5 .    | A2 . E3 . . A3 . .
D5! . . A4 . f4 . D4   | D3 . . . A2 . D3 .
. F4 . . Bb4 . f5 .    | Bb2 . . F3 . . . .
Eb5 . Bb4 . g4 . D5 .  | Eb3 . . . G3 . . .
. . Db5 . . a4 . .     | A2 . E3 . . . E3 .
. F5 . . A5 . Eb5 .    | D3 . A3 . . D3 . .
D5 . . bb4 . G4 . .    | G2 . . . D3 . . .
. Eb5 . D5 . bb4 . G4  | Eb3 . . . Bb2 . . .
A4! . . . . e5 . .     | A2 . E3 . . . A3 .
D5 . A4 . f4 . D4 .    | D3 . . . A2 . . .
. C5 . Bb4 . . g4 .    | C3 . G3 . . C3 . .
. . D5 . Eb5 . bb4 .   | Bb2 . . . F3 . . .
A4 . . db5 . . . e4    | A2 . E3 . . . . .
"""
# In the trials the low voice groups each bar 3+3+2 under the melody.
TRIAL = """
D5 . a4 F5 . e5 D5 .   | D3 . . A2 . . D3 .
. A4 . Bb4 . . g4 .    | Bb2 . . F3 . . Bb2 .
Eb5 . . D5 . G4 . a4   | C3 . . G3 . . C3 .
. E5 . Db5 . . A4 .    | A2 . . E3 . . A2 .
. F4 A4 C5 . d5 . .    | D3 . . A2 . . D3 .
G5 . . F5 . d5 Bb4 .   | G2 . . D3 . . G3 .
Eb5 . D5 . . C5 . bb4  | Eb3 . . Bb2 . . G3 .
A4! . . . . e4 . .     | A2 . . E3 . . . .
. D5 . A5 . g5 F5 .    | Bb2 . . F3 . . D3 .
E5 . c5 . G5 . . e5    | C3 . . G3 . . C3 .
F5 . . A4 . C5 . d5    | D3 . . A2 . . D3 .
. Bb4 . G4 . . D4 .    | G2 . . D3 . . G3 .
A4 . d5 F5 . . eb5 .   | D3 . . A2 . . D3 .
D5 . . G4 . d5 Bb4 .   | Bb2 . . F3 . . D3 .
. Eb5 . C5 . g4 . .    | C3 . . G3 . . Eb3 .
Db5 . e5 A4 . . . .    | A2 . . E3 . . . .
"""
TRAIL = """
. A4 . . E5 . d5 .     | D3 . . . . . A3 .
. . F5 . . . . .       | Bb2 . . . F3 . . .
. G5 . e5 . C5 . .     | C3 . . . G3 . . .
. a4 . . . . . .       | F3 . . . . . C4 .
D5 . . . A5 . . g5     | D3 . . . A3 . . .
. . F5 . . . . d5      | Bb2 . . . F3 . . .
B4 . . D5 . . g4 .     | G3 . . . D4 . . .
. . A4 . . . . .       | A2 . . . E3 . . .
"""
# Each outcome has its own final phrase. The open fifth leaves a shadow,
# Moon Warden descends into D minor, and First Sun lifts F to F sharp.
SKY = """
. A4 E5 . D5 . . a4    | D3 . . . A3 . . .
C5 . G5 . . . e5 .     | C3 . . . G3 . . .
F5 . D5 . . a4 . .     | Bb2 . . . F3 . . .
E5 . . A5 . . . .      | A2 . . . E3 . . .
D5! . . . a5 . . .     | D3 . . . A3 . . .
"""
WARDEN = """
. A4 . . F4 . . a4     | D3 . . . A3 . . .
Eb5 . . D5 . . bb4 .   | Eb3 . . . G3 . . .
A4 . . E4 . . db4 .    | A2 . . . E3 . . .
D4! . . . . . . .      | D3 . . . . . . .
"""
SUN = """
. A4 E5 D5 . . F#5 .   | D3 . . . A3 . . .
. G5 . . B5 . . g5     | G3 . . . D4 . . .
A5! . . e5 . F#5 . .   | F#3 . . . A3 . . .
D5 . E5 . A5 . . .     | A2 . . . E3 . . .
F#5 . . A5 . . D6! .   | D3 . . . A3 . . .
. . a5 . . . d6 .      | D4 . . . . . . .
"""
BEACONS = """
. D4 . A4 . d5 . .     | D3 . . . A3 . . .
F5 . . D5 . . bb4 .    | Bb2 . . . F3 . . .
C5 . . G5 . . e5 .     | C3 . . . G3 . . .
D5! . . . a4 . . .     | D3 . . . . . . .
"""
WINGS = """
. D4 A4 D5 . F#5 . a5  | D3 . . . A3 . . .
B5 . . G5 . . D5 .     | G3 . . . D4 . . .
E5 . G5 . B5 . . .     | E3 . . . B3 . . .
A5 . . E5 . . a4 .     | A2 . . . E3 . . .
F#5 . A5 . D6 . . e6   | D3 . . . A3 . . .
F#6! . . D6 . . . a5   | G3 . . . D4 . . .
D6! . . . . . . .      | D3 . . . D4 . . .
"""
GATE = ". A4 D5 F#5 . a5 . . | D3 . . . A3 . . ."
CLEAR = ". a4 . d5 . . . . | D3 . . . . . . ."
PIECES = [
    ("night", NIGHT, 10, True),
    ("second", SECOND, 9, True),
    ("trial", TRIAL, 8, True),
    ("trail", TRAIL, 13, True),
    ("gate", GATE, 5, False),
    ("clear", CLEAR, 6, False),
    ("sky", SKY, 9, False),
    ("warden", WARDEN, 11, False),
    ("sun", SUN, 8, False),
    ("beacons", BEACONS, 9, False),
    ("wings", WINGS, 7, False),
]


def score_bank(rooms):
    # An index record is 2048 bytes. Keep the first record intact and
    # only use a last bank with exactly seven unused record slots.
    for r in rooms:
        count = r["positions"]
        if count % 8 == 1:
            bank = r["banks"][3] + count // 8
            if bank + 1 == r["banks"][4] and bank < 256:
                return bank
    raise ValueError("No 14 KiB music slot in the six-room cartridge")


def pitch(note):
    if note == ".":
        return 0
    note = note.rstrip("!")
    semi = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[note[0].upper()]
    key = 12 * (int(note[-1]) + 1) + semi + {"": 0, "b": -1, "#": 1}[note[1:-1]]
    value = round(2048 - 131072 / (440 * 2 ** ((key - 69) / 12)))
    if not 0 < value < 2048:
        raise ValueError(note)
    return value


def render():
    lines = ["// Generated by nocturne.py"]
    songs = []
    # A lit board climbs through inversions of the same D minor ninth.
    bells = "D4 F4 A4 C5 D5 E5 F5 A5 C6 D6 E6 F6".split()
    lines.append("static const Word bells[]={" + ",".join(str(pitch(n)) for n in bells) + "};")
    lines.append(f"#define ROOT_D {1024 + (pitch('D3') >> 1)}")
    for i, (name, music, pace, loop) in enumerate(PIECES):
        lines.append(f"#define SONG_{name.upper()} {i}")
        lines.append("static const Row " + name + "_part[]={")
        bars = music.strip().splitlines()
        for bar in bars:
            lead, bass = [part.split() for part in bar.split("|")]
            if len(lead) != 8 or len(bass) != 8:
                raise ValueError(bar)
            for j, (a, b) in enumerate(zip(lead, bass, strict=True)):
                accent = 0x57 if "!" in a else 0x24 if a[0].islower() else 0x46
                if name == "trail":
                    accent = 0x23 if a[0].islower() else 0x37
                # A softer, narrower echo sits in the space after a lead
                # accent. Leave alternate pairs and phrase endings open.
                if a == "." and j in (1, 3, 5) and lead[j - 1][0].isupper():
                    a, accent = lead[j - 1], 0x15
                # CH3 plays an octave lower than a pulse at the same period.
                low = 1024 + (pitch(b) >> 1) if b != "." else 0
                swing = (1, -1)[j % 2] if loop and name != "trial" else 0
                lines.append(f"    {{{pitch(a)},{low},{accent},{pace + swing}}},")
        lines.append("};")
        count = len(bars) * 8
        if not 0 < count < 256 or (loop and count != (64 if name == "trail" else 128)):
            raise ValueError(f"Invalid step count in {name}")
        songs.append(f"    {{{name}_part,{count},{int(loop)}}},")
    lines += ["static const Song songs[]={", *songs, "};"]
    return "\n".join(lines) + "\n"
