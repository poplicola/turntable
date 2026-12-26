"""Scenery travels with the board. Its music and mood can still change in the editor."""

import re

from soundtrack import arrange, signature

PLACES = {
    "haunted": (
        "BELL HOLLOW",
        "lantern",
        "GATEHOUSE|CROW STEP|FOG BANK|NIGHT WATCH|BELL TOWER|DARK SPIRE|THE CRYPT|GHOST LIGHT|WITCHING HOUR|LAST TRAIN|LONE LANTERN|DEAD END|COLD IRON|FALLEN STAR|DAYBREAK",
    ),
    "clouds": (
        "WINDWARD",
        "thermals",
        "TAILWIND|AIR MAIL|GOOD LIFT|CIRRUS|TOPSIDE|WIND SOCK|CROSSWIND|UPDRAFT|HIGH NOON|SUN DOG|RAIN SHADOW|TAIL SPIN|WHITE OUT|BLUE HOUR|NIGHT MAIL",
    ),
    "canyon": (
        "SUN CANYON",
        "drift",
        "DRY GULCH|TWO BUTTES|THE SPRING|RED ROCK|WIND GAP|DUST BOWL|CAVE MOUTH|GOLD VEIN|HIGH MESA|LONG SHADOW|THE ARCH|SALT FLAT|RATTLESNAKE|DRY WASH|THE OUTLAW",
    ),
}

INK = {
    "haunted": [
        "100e26 302455 8769a6 fff1af",
        "100e26 331e49 69457e ffad65",
        "150f2a 241b3c 422d5e 9863ad",
        "100e28 39345a 735779 c4afd9",
        "172233 225459 43947d 9ce1a6",
        "141b32 293e50 447576 74bc99",
        "251730 703654 bf6466 ffc77b",
    ],
    "clouds": [
        "244b91 588ecd ffbc93 fff7cc",
        "463781 7561ab d58498 ffdcad",
        "4c58aa 679ad0 a9cee5 ffe9cd",
        "2e2249 773e5f b0616c e59768",
        "19425a 367f76 64bc76 d5ef91",
        "193659 326c7b 3ca574 91de7f",
        "362342 8b5461 d79463 ffe69e",
    ],
    "canyon": [
        "542749 cf5050 ff985f fff3a3",
        "522746 872c48 c65047 ffbd64",
        "462640 80404a b25445 ea8550",
        "281d38 562941 9c4549 e17b4f",
        "453344 9b6440 e9a347 fbe395",
        "3e2540 82493e c87642 fbb754",
        "20223d 493a54 927061 ffd46e",
    ],
}


def requested(text):
    text = re.sub(
        r"\b(?:no|not|without|skip) (?:a |any |the )?(?:floating islands?|\w+)",
        "",
        text.lower(),
    )
    for kind, words in (
        ("haunted", "spooky|ghosts?|haunted|eerie|gothic"),
        ("clouds", "sky islands?|clouds?|floating islands?|airships?"),
        ("canyon", "desert|canyons?|mesas?|badlands"),
    ):
        if re.search(r"\b(?:" + words + r")\b", text):
            return kind


def dress(game, place, seed, title=None):
    default, theme, names = PLACES[place]
    game["title"] = title or default
    song = signature(seed, game["title"])
    for i, stage in enumerate(game["stages"]):
        stage.update(
            place=place, name=names.split("|")[i], music=arrange(song, theme, i)
        )


def draw(d, place, n):
    # A full turn passes 160 distant pixels and 320 nearer ones. Draw
    # wrapped copies at the edges so the scenery never pops into frame.
    step = n * 5
    d.rectangle((0, 0, 159, 111), 9)
    d.rectangle((0, 0, 159, 27), 1)
    d.rectangle((0, 16, 159, 27), 2)
    for j in range(26):
        x = (j * 43 - step // 2) % 160
        y = (j * 13 + 1) % 15
        d.point((x, y), 3 if j % 3 else 2)
    for x in (115 - step // 2, 275 - step // 2):
        d.ellipse((x - 8, 2, x + 8, 18), 3)
        if place == "haunted":
            for k in range(3):
                p = x - 28 + k * 7
                y = 6 + k % 2 * 3
                d.line((p - 2, y, p, y + 2, p + 2, y), 0)
    for j in range(14):
        x = (j * 23 - step) % 320 - 12
        y = 10 + j * 7 % 12
        if place == "haunted":
            d.polygon(((x - 14, 27), (x, y + 4), (x + 21, 27)), 5)
            d.rectangle((x - 4, y, x + 4, 25), 4)
            d.polygon(((x - 6, y), (x, y - 8), (x + 6, y)), 4)
            d.polygon(((x - 6, y), (x, y - 8), (x - 2, y)), 5)
            d.line((x - 2, y + 2, x - 2, y + 4), 7)
            d.line((x + 1, y + 2, x + 1, y + 4), 7)
            d.line((x + 7, y - 2, x + 7, y + 9), 4)
            d.line((x + 5, y + 1, x + 9, y + 1), 4)
        elif place == "canyon":
            d.polygon(
                (
                    (x - 15, 28),
                    (x - 6, y + 7),
                    (x - 5, y),
                    (x + 5, y),
                    (x + 7, y + 10),
                    (x + 14, 28),
                ),
                5,
            )
            d.polygon(((x - 6, y + 1), (x - 5, y), (x + 5, y), (x + 5, y + 2)), 7)
            d.line((x - 3, y + 2, x - 4, y + 8), 6, 2)
        else:
            d.ellipse((x - 12, y + 4, x + 12, y + 12), 7)
            d.ellipse((x - 6, y, x + 6, y + 9), 7)
    for j in range(24):
        x = (j * 37 - step * 2) % 160
        y = 29 + j * 17 % 78
        d.line((x, y, x + 4 + j % 7, y), 10)
    if place == "canyon":
        for j in range(12):
            x = (j * 51 - step * 2) % 320 - 5
            y = 32 + j * 29 % 76
            d.line((x, y - 8, x, y), 4, 2)
            d.line((x - 3, y - 6, x - 3, y - 3, x + 3, y - 3, x + 3, y - 5), 4)
    else:
        for j in range(11):
            x = (j * 59 - step * 2) % 320 - 14
            y = 28 + j * 31 % 80
            d.polygon(((x - 9, y), (x - 1, y + 10), (x + 7, y)), 5)
            d.polygon(((x - 8, y), (x - 1, y + 9), (x - 3, y)), 4)
            d.ellipse((x - 9, y - 3, x + 7, y + 1), 6)
            if place == "haunted":
                d.line((x - 1, y - 11, x - 1, y - 2), 4, 2)
                d.line((x - 5, y - 8, x + 3, y - 8), 4, 2)
            else:
                d.line((x, y, x, y + 10), 11)
