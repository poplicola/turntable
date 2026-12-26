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
# The first four bytes are the player header. Pitch, duty, and
# arrangement choices share the two bytes after flags and tempo.
TONES = ("flute", "pluck", "bell", "reed")
GROOVES = ("lilt", "march", "skip", "pulse", "none")
STYLES = {
    "harbor": ("flute", "lilt"),
    "orchard": ("pluck", "skip"),
    "crystal": ("bell", "lilt"),
    "lantern": ("bell", "none"),
    "cinder": ("reed", "march"),
    "thermals": ("flute", "skip"),
    "regatta": ("pluck", "pulse"),
    "drift": ("bell", "skip"),
    "undertow": ("reed", "pulse"),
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
        or set(value) - {"theme", "frames", "notes", "sfx", "transpose", "cues", "tone", "groove", "variation"}
    ):
        raise ValueError(
            "music needs a theme name or an object with theme, frames, notes, transpose, sfx, cues, tone, groove or variation"
        )
    if value.get("theme", "auto") not in ("auto", *THEMES):
        raise ValueError("Unknown music theme")
    for k, a, b in (("frames", 8, 28), ("transpose", -5, 5)):
        if k in value and (type(value[k]) != int or not a <= value[k] <= b):
            raise ValueError(f"music.{k} must be an integer from {a} to {b}")
    if type(value.get("sfx", True)) != bool:
        raise ValueError("music.sfx must be true or false")
    if type(value.get("variation", True)) != bool:
        raise ValueError("music.variation must be true or false")
    for key, choices in (("tone", TONES), ("groove", GROOVES)):
        if key in value and value[key] not in choices:
            raise ValueError(f"Choose music.{key} from " + ", ".join(choices))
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
    tone, groove = STYLES[name]
    tone_id = TONES.index(options.get("tone", tone))
    rhythm = GROOVES.index(options.get("groove", groove))
    result = bytes(
        [
            3 if options.get("sfx", True) else 1,
            options.get("frames", frames),
            width | tone_id << 2 | (key % 12) << 4,
            int(driving) | rhythm << 1 | int(not options.get("variation", True)) << 4 | int(mode!="major") << 5,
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
    return f"{name.title()} · {round(1800 / track[1])} BPM · {TONES[(track[2] >> 2) & 3]} / {GROOVES[(track[3] >> 1) & 7]}" + (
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


def island_variant(w):
    return hashlib.sha256(w["title"].encode()).digest()[0]


def island_track(w, index, mode, trial=None):
    fallback = island_theme(w, index, mode)
    setting = island_setting(w, mode, trial)
    return compile_track(setting, fallback, island_variant(w))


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


# Each pair contains two eight-bar parts over the theme's original bass
# changes. Digits name scale steps. a/b/c sing the player's three notes,
# A/B/C move the same idea to the local chord. A dash lets a note decay.
# The eight cells at the top of every part are also the title signature.
PARTS = {
    # A skipping call and a long answer on the river.
    "harbor": (
        "a-bc--5- 6--54-3- 3-6-8-76 4--26--- 5-A-B-C- 85-3-5-- 6-54-2-3 3--21---",
        "a--b-c-- 4-65-4-- 6-8-93-- 4--6-42- 5-7-9-8- c-b-a-35 6--4-62- 3-2-1---",
    ),
    # Short pickups play against the backbeat.
    "orchard": (
        "ab-c-6-- 5-32-1-3 4--24-6- 57-9-75- a-bc--5- 6-8-64-- 5-79-7-5 3--2-1--",
        "a-b-c--4 3-5--32- 2-46-4-2 7--57-9- c-b-a-3- 4-6-84-6 7--59-5- 3-21--5-",
    ),
    # The long rests let the bell fade and the low pulse answer.
    "crystal": (
        "a--b-c-- 6-8--36- 4---6-8- 7-5--3-- 1--a-bc- 9--7-5-- 68--4-6- 3-2--1--",
        "a-b---c- 8--6-3-- 4-6--8-- 5--73--- c--b-a-- 2-5--97- 6--4-2-- 35--1---",
    ),
    # Leave room around each footstep. A second voice enters on the seventh.
    "lantern": (
        "a--b--c- 8---6-3- 5--7---- C--B-A-- 6-8---4- 3--2-1-- 2---5-7- 5--3-1--",
        "a---b-c- 6--3--8- 7---5-3- 7--9-4-- 8--6-4-- a-b--c-- 7-5---2- 3--21---",
    ),
    # Two attacks on the pedal tone, a climb, then a low answer.
    "cinder": (
        "ab-c-151 1-1-53-5 6-83-68- 9975-72- 4-46-8-6 cb-a-151 7-94-72- 552-75--",
        "a-bc11-5 31-51-35 86-33-68 5-27-9-5 68-64-24 a-b-c-53 4-27-974 75-25--5",
    ),
    # Glide below the ring signal. The third bar lets the lead fall
    # away before the quieter answer on the fourth.
    "thermals": (
        "ab-c--35 6-54-6-- 5-27-52- 35-6-56- AB--C-53 5-31-5-- 42-64-2- 5--275--",
        "a-bc-5-3 46-4--64 52-5-42- 6-31-6-- C-B-A-35 35-1-3-- 6-42-4-2 2-57--5-",
    ),
    # Lay back between gates. The reply leans forward into the next turn.
    "regatta": (
        "ab-c-35- 7-9-75-2 3-58-53- 6--386-3 A-BC-64- 53-1-358 9-64-24- 7-52--75",
        "a-bc--58 97-5-27- c-b-a-35 68-63-3- 4-68--64 5-32-15- 2-49-6-4 57--9-75",
    ),
    # A Dorian turn, then clipped offbeats. End on a weak pluck
    # and two rests so a gate signal can cut through the turnaround.
    "drift": (
        "a-bc--32 4-65-4-6 6-38-6-3 7-53-5-- c--ba-35 7-52-75- 4-72-4-7 --32-1--",
        "a-bc-35- 4-65-4-2 A-BC-6-3 3-57-53- 8-53-2-1 5-27-5-7 4-76-2-4 --53235-",
    ),
    # Keep the racing pulse low until the victory call. Save the
    # bright register for a pass, even on the second lap of the tune.
    "undertow": (
        "ab-c1-51 3-15-31- 63-16-31 7--427-4 3-57-31- 4-61-4-6 ABC-52-5 31-51---",
        "a-bc-153 1-35-131 6-31-363 47-2-424 53-53-13 6-41-64- 57-52-75 c-b-a-1-",
    ),
}

# Choose which of the paired lines supplies each bar. The chord never
# moves. Five different pickups combine with answers and turnarounds for
# a full fifteen-stage game. Each form quotes the call again after bar 1.
VOICINGS = (
    "00000000", "11111111", "00111100", "11000011", "01100111",
    "01010101", "10000111", "01000100", "10110101", "00010100",
    "01101100", "11100001", "00100011", "10101111", "00101101",
)
OPENINGS = {
    "harbor": ("ab--c-3-", "a-b-c--5", "ab-c5-3-"),
    "orchard": ("a-bc--46", "ab--c-64", "abc--46-"),
    "crystal": ("a--bc--3", "a-b-c---", "a---bc--"),
    "lantern": ("a-b---c-", "a--b-c--", "a-b-c---"),
    "cinder": ("abc--531", "a-b-c513", "ab--c-51"),
    "thermals": ("abc--353", "a-b-c-53", "ab--c-35"),
    "regatta": ("abc--535", "a-b-c-35", "ab--c-58"),
    "drift": ("ab--c-35", "a-b-c--3", "abc--53-"),
    "undertow": ("abc--151", "a-b-c513", "ab--c-15"),
}
HITS = {
    "harbor": (5, 4, 0), "orchard": (9, 5, 0), "crystal": (10, 7, 3),
    "lantern": (8, 7, 0), "cinder": (7, 6, 0), "thermals": (10, 9, 2),
    "regatta": (7, 0), "drift": (10, 3), "undertow": (6, 0),
}


def score_book():
    """These scale-degree lines also drive Sound.html. No new ROM fields."""
    book = {}
    for theme, (_, _, _, mode, roots, _) in THEMES.items():
        lines = [line.split() for line in PARTS[theme]]
        assert all(len(line) == 8 and all(len(bar) == 8 for bar in line) for line in lines)
        parts = ["".join(lines[int(bit)][i] for i, bit in enumerate(row)) for row in VOICINGS]
        entries = (lines[0][0], lines[1][0], *OPENINGS[theme])
        parts = [entries[i % len(entries)] + part[8:] for i, part in enumerate(parts)]
        if theme == "thermals":
            # The earlier flying theme kept the ring sound audible on the first lap.
            parts[0] = "ab-c3-52" "34-5-67-" "5-36-52-" "32-4-33-" "ab-85-54" "36-5-67-" "5b3c-5a-" "34-4321-"
        book[theme] = dict(
            scale=SCALES[mode], mode=mode, roots=[(int(n) + 2) % 7 - 3 for n in roots],
            hit=HITS[theme],
            lines=parts,
        )
    return book


BOOK = score_book()


def score_phrase(call, theme, stage=0, key=None):
    """Write a score from three diatonic steps, with space for the game cues."""
    if (not isinstance(call, (list, tuple)) or len(call) != 3
            or any(type(n) is not int or not 0 <= n <= 8 for n in call)):
        raise ValueError("Choose three scale steps from 0 to 8")
    plan = BOOK[theme]
    line = plan["lines"][stage % len(VOICINGS)]
    root = (THEMES[theme][2] if key is None else key) % 12
    # Keep the full call in range, including the octave-up pickup, when
    # a creator transposes a theme in the editor. Never clip a single note.
    base = 25 + (root if root < 10 else root - 12)

    def note(n):
        return spelling(base + plan["scale"][n % 7] + 12 * (n // 7))

    melody = []
    for i, token in enumerate(line):
        if token == "-":
            melody.append("-")
        elif token.isdigit():
            melody.append(note(int(token) - 1))
        else:
            shift = plan["roots"][i >> 3] if token.isupper() else 0
            melody.append(note(call["abc".index(token.lower())] + shift))
    cues = dict(
        pickup=" ".join(note(n + 7) for n in call),
        clear=" ".join(note(n) for n in (*call, 0 if call[2] == 7 else 7)),
        hurt=" ".join(spelling(13 + root + n) for n in plan["hit"]),
    )
    return dict(notes=" ".join(melody), cues=cues)


def arrange(index, theme, stage=0):
    """Bring the call back in the melody, the pickup and the finish."""
    return dict(
        theme=theme,
        frames=THEMES[theme][0] + (index + stage % 5) % 3 - 1,
        **score_phrase(CONTOURS[index], theme, stage),
    )


def score_pair(pair, course, stage, identity):
    # A day, night and sky map can share a backing. Use a fresh take
    # each time that happens while keeping the same three-note opening.
    themes = (
        ("harbor", "orchard", "crystal", "thermals", "cinder")[stage],
        ("lantern", "drift", "crystal", "undertow", "cinder")[stage],
        ("thermals", "regatta", "drift", "thermals", "undertow")[stage],
    )
    for mode, world in enumerate((*pair, course)):
        theme = themes[mode]
        take = stage + 5 * mode if theme in themes[:mode] else stage
        world["music"] = arrange(identity, theme, take)
    course["music"]["frames"] += 1


def match_signature(setting):
    """Only infer a generated identity from an exact opening cue."""
    if isinstance(setting, dict) and setting.get("theme") == "harbor":
        for i in range(len(CONTOURS)):
            if setting.get("cues", {}).get("pickup") == arrange(i, "harbor")["cues"]["pickup"]:
                return i
    return None
