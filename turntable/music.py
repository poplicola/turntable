"""Compile one original score into fixed ROM so the camera never changes the song."""

from .world import WorldError

MAGIC = b"TTSCORE1"
SIZE = 105

# Indices correspond to the pulse periods in runtime/main.c. Keep the first
# ten stable as the receiver, movement cues and glider use them directly.
NOTES = [
    "-",
    "E3",
    "B3",
    "E4",
    "G4",
    "A4",
    "B4",
    "D5",
    "E5",
    "G5",
    "C4",
    "D4",
    "F4",
    "F#4",
    "C5",
    "F5",
    "F#5",
    "A5",
    "B5",
]
# Wave periods for a four-bar progression. Each number lasts two melody steps.
ISLAND = (
    1253,
    1517,
    1650,
    1517,
    1046,
    1379,
    1547,
    1379,
    1379,
    1602,
    1714,
    1602,
    1155,
    1452,
    1602,
    1452,
)
CHASE = (
    1452,
    1650,
    1750,
    1650,
    1297,
    1547,
    1673,
    1547,
    1155,
    1452,
    1602,
    1452,
    1379,
    1602,
    1714,
    1602,
)
DUSK = (
    1379,
    1379,
    1602,
    1517,
    1155,
    1155,
    1452,
    1694,
    1253,
    1253,
    1517,
    1650,
    1046,
    1046,
    1379,
    1547,
)

# Alternating high and low answers under a two-flash signal.
# E2 B2 E3 D3 | C3 G2 C2 G2 | B2 D3 G3 D3 | A2 D3 F#3 D3
LIGHTHOUSE = (
    1253,
    1517,
    1650,
    1602,
    1547,
    1379,
    1046,
    1379,
    1517,
    1602,
    1714,
    1602,
    1452,
    1602,
    1694,
    1602,
)

# Each row is two bars. A dash lets the previous envelope ring out.
TUNES = {
    "coast": (
        12,
        ISLAND,
        """
        E4 - A4 B4 - A4 E4 -   G4 - E4 - B3 - E4 G4
        A4 - B4 - E5 - B4 A4   D5 - - A4 G4 - B3 -
        E4 - A4 B4 - E5 G5 -   E5 - B4 - A4 G4 E4 -
        B3 - E4 A4 - B4 A4 -   G4 - B3 - E4 - - -
    """,
    ),
    "orbit": (
        12,
        ISLAND,
        """
        E3 E4 B4 - D5 B4 G4 -  B3 A4 B4 - G5 E5 B4 -
        B3 - A4 B4 E5 - A4 -   G4 - D5 - A4 G4 B3 -
        E3 E4 B4 - D5 B4 G5 -  E5 - B4 A4 E4 - A4 -
        B3 A4 E5 - B4 - A4 -   D5 - G4 - B3 E4 - -
    """,
    ),
    "chase": (
        10,
        CHASE,
        """
        A4 A4 - C5 E5 - C5 B4   A4 - C5 - F5 E5 C5 -
        D5 D5 - A4 F4 A4 D5 -   B4 - G4 - A4 B4 D5 E5
        A5 - E5 C5 - A4 B4 C5   F5 E5 C5 - A4 - C5 -
        D5 - A4 D5 F5 - E5 D5   B4 G4 D5 - G4 - B4 -
    """,
    ),
    "lighthouse": (
        14,
        LIGHTHOUSE,
        """
        E5 E5 B4 - - G4 B4 -   G4 - E4 - D4 E4 G4 -
        D5 D5 B4 - - G4 A4 -   B4 A4 - F#4 - D4 E4 -
        E5 E5 B4 - - D5 G5 -   E5 - C5 G4 - E4 G4 -
        B4 - D5 - G5 - E5 D5   A4 - F#4 A4 - B4 D5 -
    """,
    ),
    "dusk": (
        16,
        DUSK,
        """
        B4 - - - A4 G4 - -     F#4 - - A4 D5 - - -
        E5 - B4 - - G4 - -     E4 - G4 - C5 - - -
        D5 - - B4 G4 - A4 -    F#4 - A4 - - D5 - -
        B4 - G4 - E4 - - -     G4 - E4 - D4 - - -
    """,
    ),
}


def song_bytes(world):
    """One tempo byte, 64 pulse indices, then 16 little-endian bass periods."""
    music = world.get("music", "orbit" if world["theme"] == "orbit" else "coast")
    if music == "off":
        return MAGIC.ljust(SIZE, b"\0")
    if isinstance(music, str) and music in TUNES:
        tempo, bass, melody = TUNES[music]
        notes = melody.split()
    elif isinstance(music, dict) and music.keys() - {"backing"} == {"notes"}:
        backing = music.get("backing", "coast")
        if not isinstance(backing, str) or backing not in TUNES:
            raise WorldError("music.backing must be coast, orbit, chase, dusk or lighthouse")
        tempo, bass, _ = TUNES[backing]
        notes = music["notes"]
        if not isinstance(notes, list) or len(notes) not in (8, 16, 32, 64):
            raise WorldError("music.notes needs 8, 16, 32 or 64 notes including rests")
        for i, note in enumerate(notes, 1):
            if note not in NOTES:
                raise WorldError(f"music.notes step {i} needs one of {' '.join(NOTES)}")
        notes = notes * (64 // len(notes))
    else:
        raise WorldError(
            "music must be coast, orbit, chase, dusk, lighthouse, off or {notes, backing?}"
        )
    record = MAGIC + bytes([tempo]) + bytes(NOTES.index(note) for note in notes)
    record += b"".join(period.to_bytes(2, "little") for period in bass)
    assert len(record) == SIZE
    return record


def songbook():
    """Single source of score data for the offline editor and Python."""
    return {
        "notes": NOTES,
        "songs": {
            name: list(song_bytes({"theme": "meadow", "music": name})) for name in (*TUNES, "off")
        },
    }
