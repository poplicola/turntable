"""Compile original CGB arrangements. One track is 128 bytes, shared by both runtimes."""

import hashlib
import re

# tempo (frames per eighth), pulse width, transposition, mode, eight bar roots,
# and four lead phrases in scale degrees. '-' lets a pluck decay.
THEMES = {
    "harbor": (17, 2, 2, "major", "14625141", ("3-5-62-3", "-21-53--", "65-32-12", "4-3-21--")),
    "orchard": (14, 1, 5, "major", "41251451", ("-35-43-1", "23-56-5-", "43-21-32", "-5-4321-")),
    "crystal": (19, 0, 4, "dorian", "16431541", ("5--3-2-6", "-3--42--", "1-35-7--", "6--4-31-")),
    "lantern": (21, 2, 1, "minor", "16374151", ("3--2-1--", "-5-43--2", "1-3--21-", "-4-32---")),
    "cinder": (13, 1, 0, "minor", "11654175", ("1-53-21-", "2-1-5-34", "6-53-1-2", "-4321-21")),
    "thermals": (12, 2, 3, "major", "14563125", ("15-63-52", "34-5-67-", "5-36-52-", "32-4-31-")),
    "regatta": (11, 1, 2, "major", "15164125", ("3-356-2-", "-121-5-3", "45-632-5", "6-543-1-")),
    "drift": (13, 0, 3, "dorian", "14631571", ("5-23-67-", "1-53-4-2", "2-42-6-5", "-321-51-")),
    "undertow": (10, 2, 1, "minor", "11673451", ("151-31-2", "-43-21-5", "1-35-7-6", "5-41-321")),
}
SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
}
# Each theme has a short signature. The same intervals reappear at the
# finish so progress is recognizable even with the music switched off.
SIGNALS = {
    "harbor": ("D5 F#5 A5", "D4 A4 F#5 D5", "A3 F3 D3"),
    "orchard": ("A4 C5 F5", "C5 A4 C5 F5", "F4 D4 A3"),
    "crystal": ("B4 E5 F#5", "E4 B4 F#5 E5", "B3 A3 E3"),
    "lantern": ("G#4 E5", "C#4 G#4 E5 C#5", "E4 D4 G#3"),
    "cinder": ("G4 C5", "C4 D#4 G4 C5", "G3 D#3 C3"),
    "thermals": ("D#5 A#5", "A#4 D#5 G5 A#5", "G4 F4 C4"),
    "regatta": ("A4 D5", "D4 F#4 A4 D5", "F#3 D3"),
    "drift": ("F5 G5", "D#4 A#4 C5 D#5", "G#3 D#3"),
    "undertow": ("E5 G#5", "C#4 G#4 C#5 E5", "E3 C#3"),
}
CUE_NAMES = ("pickup", "clear", "hurt")

OPTIONS = ("auto", "effects", "off", *THEMES)
MAGIC = b"TTSONIC1"
RACE_OFFSET = 0x7B00
LIGHT = {"sunset": "regatta", "ice": "drift", "moon": "undertow"}


def pitch(token):
    """The driver indexes C2 through B6. Zero means no trigger."""
    if token == "-":
        return 0
    if not re.fullmatch(r"[A-G]#?[3-6]", token) or token[:2] in ("B#", "E#"):
        raise ValueError(f"Use C3 through B6 or - for a rest. Got {token!r}")
    return 1 + (int(token[-1]) - 2) * 12 + "C D EF G A B".index(token[0]) + int("#" in token)


def validate(value):
    if isinstance(value, str) and value in OPTIONS:
        return
    if (
        not isinstance(value, dict)
        or not value
        or set(value) - {"theme", "frames", "notes", "sfx", "transpose", "cues"}
    ):
        raise ValueError(
            "music needs a theme name or an object with theme, frames, notes, transpose, sfx or cues"
        )
    if value.get("theme", "auto") not in ("auto", *THEMES):
        raise ValueError("Unknown music theme")
    for k, a, b in (("frames", 8, 28), ("transpose", -5, 5)):
        if k in value and (type(value[k]) != int or not a <= value[k] <= b):
            raise ValueError(f"music.{k} must be an integer from {a} to {b}")
    if type(value.get("sfx", True)) != bool:
        raise ValueError("music.sfx must be true or false")
    if "cues" in value:
        cues = value["cues"]
        if not isinstance(cues, dict) or set(cues) - set(CUE_NAMES):
            raise ValueError("Use pickup, clear or hurt in music.cues")
        for phrase in cues.values():
            if not isinstance(phrase, str) or not 1 <= len(phrase.split()) <= 4 or "-" in phrase:
                raise ValueError("Give each cue 1–4 notes")
            for token in phrase.split():
                pitch(token)
    if "notes" in value:
        notes = value["notes"]
        if not isinstance(notes, str) or len(notes.split()) not in (8, 16, 32, 64):
            raise ValueError("Use 8, 16, 32 or 64 space-separated notes")
        for note in notes.split():
            pitch(note)


def compile_track(setting, fallback, variant=0):
    validate(setting)
    if setting == "off":
        return bytes(128)
    if setting == "effects":
        return bytes([2]) + compile_track(fallback, fallback)[1:]
    options = setting if isinstance(setting, dict) else {"theme": setting}
    name = options.get("theme", "auto")
    automatic = name == "auto"
    if automatic:
        name = fallback
    else:
        variant = 0
    frames, width, key, mode, roots, phrases = THEMES[name]
    scale = SCALES[mode]
    key += options.get("transpose", 0) + (variant % 3 if automatic else 0)
    octave = 1 if key < 0 else 0

    def degree(n):
        return scale[n % 7] + 12 * (n // 7) + key

    lead = []
    bass = []
    reply = []
    custom = [pitch(t) for t in options.get("notes", "").split()]
    driving = name in ("regatta", "drift", "undertow", "cinder", "thermals")
    for i, degree_char in enumerate(roots):
        root = int(degree_char) - 1
        # A second answer to the opening phrase at the end of each group.
        pattern = phrases[(i + (variant // 3) % 4) % 4]
        for j, ch in enumerate(pattern):
            if custom:
                lead.append(custom[(8 * i + j) % len(custom)])
            elif ch == "-":
                lead.append(0)
            else:
                offset = int(ch) - 1
                if i in (3, 7) and j >= 4:
                    offset = 0 if i == 7 else 2
                elif i >= 4 and j % 3 == 1:
                    offset += 2
                lead.append(25 + degree(offset))
        tonic = 1 + degree(root) + octave * 12
        fifth = 1 + degree(root + 4) + octave * 12
        bass.extend(
            [
                tonic,
                fifth if driving else 0,
                tonic + 12 if driving else fifth,
                fifth if driving or i % 2 else 0,
            ]
        )
        reply.extend([13 + degree(root + 2), 13 + degree(root + 4)])
    cues = []
    for label, source in zip(CUE_NAMES, SIGNALS[name], strict=True):
        phrase = options.get("cues", {}).get(label)
        if phrase:
            notes = [pitch(token) for token in phrase.split()]
        else:
            shift = options.get("transpose", 0) + (variant % 3 if automatic else 0)
            notes = [pitch(token) + shift for token in source.split()]
        cues.extend(notes + [0] * (4 - len(notes)))
    result = bytes(
        [
            3 if options.get("sfx", True) else 1,
            options.get("frames", frames),
            width,
            int(driving),
            *cues,
            *lead,
            *bass,
            *reply,
        ]
    )
    assert len(result) == 128 and max(result[16:]) <= 60
    return result


def island_setting(w, mode, trial=None):
    setting = w.get("music", "auto")
    if mode == 2:
        if trial and "music" in trial:
            return trial["music"]
        if setting not in ("off", "effects"):
            return {
                "theme": "auto",
                "sfx": setting.get("sfx", True) if isinstance(setting, dict) else True,
            }
    return setting


def describe(setting, fallback):
    if setting == "off":
        return "Silent"
    if setting == "effects":
        return "Effects only"
    name = setting if isinstance(setting, str) else setting.get("theme", "auto")
    if name == "auto":
        name = fallback
    track = compile_track(setting, fallback)
    return f"{name.title()} · {round(1800 / track[1])} BPM" + (
        " · Custom melody" if isinstance(setting, dict) and "notes" in setting else ""
    )


def island_theme(w, index, mode):
    fallback = ("harbor", "orchard", "crystal", "thermals", "cinder")[index]
    if w.get("theme") == "frost":
        fallback = "crystal"
    if w.get("theme") == "ember":
        fallback = "cinder"
    if mode == 1:
        fallback = "lantern"
    if mode == 2:
        fallback = "thermals"
    return fallback


def island_track(w, index, mode, trial=None):
    fallback = island_theme(w, index, mode)
    setting = island_setting(w, mode, trial)
    seed = hashlib.sha256(w["title"].encode()).digest()[0]
    return compile_track(setting, fallback, seed)


def install(rom, bank, worlds, evening, trials):
    start = rom.index(MAGIC, 252 * bank, 253 * bank) + len(MAGIC)
    for mode, group in enumerate((worlds, evening, worlds)):
        for i, w in enumerate(group):
            at = start + 128 * (mode * 5 + i)
            rom[at : at + 128] = island_track(w, i, mode, trials[i] if mode == 2 and trials else None)


def racing(c):
    return compile_track(c.get("music", "auto"), LIGHT[c["light"]])


# Three rising scale degrees follow the player from map to map. Emit plain
# notes so musicians can change the idea without needing the generator.
CONTOURS = (
    (0, 1, 4),
    (0, 2, 4),
    (0, 2, 5),
    (0, 3, 4),
    (0, 4, 5),
    (0, 4, 6),
    (2, 3, 7),
    (2, 4, 7),
    (2, 5, 7),
    (4, 5, 7),
    (4, 6, 7),
    (4, 7, 8),
)
NOTE_NAMES = "C C# D D# E F F# G G# A A# B".split()


def spelling(n):
    if not n:
        return "-"
    octave, step = divmod(n - 1, 12)
    return NOTE_NAMES[step] + str(2 + octave)


def signature(seed, title):
    digest = hashlib.sha256(f"{title}/{seed}".encode()).digest()
    return int.from_bytes(digest[:2], "big") % len(CONTOURS)


def arrange(index, theme, stage=0):
    """Bring back the first bar as a pickup and answer it at the finish."""
    tempo, _, key, scale, *_ = THEMES[theme]
    steps = SCALES[scale]

    def note(n):
        return spelling(25 + key + steps[n % 7] + 12 * (n // 7))

    a, b, c = CONTOURS[index]
    call = [note(n) for n in (a, b, c)]
    bright = [note(n + 7) for n in (a, b, c)]
    melody = [spelling(n) for n in compile_track(theme, theme)[16:80]]
    # Keep the racing rhythm tight. Leave more air for the night voyage.
    rest = theme == "lantern"
    quick = theme in ("regatta", "undertow", "thermals", "cinder")
    offsets = (0, 3, 6) if rest else (0, 1, 3) if quick else (0, 2, 3)
    for bar in (0, 4):
        line = call if not bar else [note(a), note(b), note(7 if c < 7 else 9)]
        melody[8 * bar : 8 * bar + offsets[-1] + 1] = ["-"] * (offsets[-1] + 1)
        for pos, keyname in zip(offsets, line, strict=True):
            melody[8 * bar + pos] = keyname
    # Use the second half to answer the call with a different rhythm.
    answer = (c, b, a) if stage % 2 else (b, c, a)
    for pos, degree in zip(
        ((1, 3, 6), (0, 3, 5), (0, 2, 6), (1, 4, 5), (0, 1, 5))[stage], answer, strict=True
    ):
        melody[48 + pos] = note(degree)
    melody[-4:] = [note(2), note(1), note(0), "-"]
    return dict(
        theme=theme,
        frames=tempo + (index + stage) % 3 - 1,
        notes=" ".join(melody),
        cues=dict(pickup=" ".join(bright), clear=" ".join([*call, note(7)]), hurt=SIGNALS[theme][2]),
    )


def score_pair(pair, course, stage, identity):
    day, dark = pair
    day["music"] = arrange(
        identity, ("harbor", "orchard", "crystal", "thermals", "cinder")[stage], stage
    )
    dark["music"] = arrange(
        identity, ("lantern", "drift", "crystal", "undertow", "cinder")[stage], stage
    )
    course["music"] = arrange(
        identity, ("thermals", "regatta", "drift", "thermals", "undertow")[stage], stage
    )
    course["music"]["frames"] += 1


def match_signature(setting):
    """Only infer a generated identity from an exact opening cue."""
    if isinstance(setting, dict) and setting.get("theme") == "harbor":
        for i in range(len(CONTOURS)):
            if setting.get("cues", {}).get("pickup") == arrange(i, "harbor")["cues"]["pickup"]:
                return i
    return None
