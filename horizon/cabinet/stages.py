"""Hand-built seven by seven dioramas. Coordinates are [column,row], from zero."""

from copy import deepcopy

MODES = ("vault", "golf", "flight", "tactics", "slide")
NAMES = ("ECHO VAULT", "CLOUD NINE", "STAR MAIL", "EMBER WATCH", "FROST FREIGHT")
THEMES = ("lantern", "orchard", "thermals", "cinder", "crystal")


def stage(name, board, start, exit, limit, **features):
    return dict(
        name=name,
        terrain=board.split(),
        start=start,
        exit=exit,
        limit=limit,
        **features,
    )


STAGES = {
    "vault": [
        stage(
            "FIRST LOCK",
            "~~~~~~~ ~..#..~ ~.#1..~ ~..11.~ ~.#.#.~ ~.....~ ~~~~~~~",
            [1, 5],
            [5, 1],
            24,
            keys=[[1, 1], [5, 5]],
            guards=[],
        ),
        stage(
            "BLUE SENTINEL",
            "~~...~~ ~.11#.~ ~.##..~ ..1.1.. .#..#1. ~..#..~ ~~...~~",
            [3, 6],
            [2, 0],
            30,
            keys=[[0, 3], [5, 1], [1, 1]],
            guards=[[[2, 3], [3, 3], [4, 3], [3, 3]]],
        ),
        stage(
            "TWIN SHADOWS",
            "~~111~~ ~.1#1.~ ..#.#.. .11.11. .#.#.#. ~..1..~ ~~...~~",
            [3, 6],
            [3, 0],
            36,
            keys=[[0, 2], [6, 2], [3, 2]],
            guards=[[[1, 3], [2, 3], [3, 3], [2, 3]], [[4, 3], [5, 3], [6, 3], [5, 3]]],
        ),
    ],
    "golf": [
        stage(
            "DOGLEG",
            "~~~~~~~ ~..111~ ~.#11.~ ~..~~~~ ~.#~~~~ ~..~~~~ ~~~~~~~",
            [1, 5],
            [5, 1],
            5,
        ),
        stage(
            "STEP UP",
            "~~...~~ ~.1#22~ ~.1112~ ~..~.~~ ~~.#..~ ~....1~ ~~...~~",
            [2, 6],
            [5, 1],
            4,
        ),
        stage(
            "FALL LINE",
            "~~.1.~~ ~..#.1~ .1~~~12 .1#2#12 .12.21. ~.#.#.~ ~~...~~",
            [3, 6],
            [3, 0],
            5,
        ),
    ],
    "flight": [
        stage(
            "POST RUN",
            "~~...~~ ~..1..~ ..111.. .11211. ..111.. ~..1..~ ~~...~~",
            [3, 6],
            [3, 0],
            18,
            rings=[[1, 4, 0], [3, 3, 1], [5, 2, 0]],
        ),
        stage(
            "JET STREAM",
            "~~~.~~~ ~11.11~ ~12221~ .1.1.1. ~12221~ ~11.11~ ~~~.~~~",
            [0, 3],
            [6, 3],
            23,
            rings=[[1, 1, 1], [3, 2, 1], [3, 3, 0], [5, 5, 1]],
        ),
        stage(
            "NIGHT SHIFT",
            "~~...~~ ~.121.~ .12.21. .2...2. .12.21. ~.121.~ ~~...~~",
            [3, 6],
            [3, 0],
            29,
            rings=[[1, 3, 1], [2, 1, 0], [5, 2, 1], [4, 4, 1], [3, 3, 0]],
        ),
    ],
    "tactics": [
        stage(
            "THE CROSSING",
            "~~~~~~~ ~..1..~ ~.111.~ ~~#1#~~ ~.111.~ ~.....~ ~~~~~~~",
            [3, 5],
            [3, 1],
            20,
            enemies=[[4, 1]],
        ),
        stage(
            "FLANKING FIRE",
            "~~...~~ ~.1#1.~ .11.11. .#..1#. ..1#1.. ~.1.1.~ ~~...~~",
            [3, 6],
            [3, 0],
            24,
            enemies=[[1, 2], [5, 2]],
        ),
        stage(
            "ASHEN THRONE",
            "~~121~~ ~11#11~ .1.1.1. ..#.#.. .1...1. ~1.#.1~ ~~...~~",
            [3, 6],
            [3, 0],
            27,
            enemies=[[1, 2], [5, 2], [3, 2]],
        ),
    ],
    "slide": [
        stage(
            "FIRST FREIGHT",
            "~~~~~~~ ~.....~ ~..#..~ ~..==.~ ~..#..~ ~.....~ ~~~~~~~",
            [1, 3],
            [5, 3],
            14,
            crates=[[2, 3]],
            pads=[[5, 3]],
        ),
        stage(
            "COLD STORAGE",
            "~~...~~ ~.....~ ~.#=#.~ ..===.. ~.#=#.~ ~.....~ ~~...~~",
            [3, 6],
            [3, 1],
            22,
            crates=[[3, 4], [2, 3]],
            pads=[[3, 1], [5, 3]],
        ),
        stage(
            "DRIFT ICE",
            "~~...~~ ~....#~ ~.===.~ ..=.=.. ~.===.~ ~#....~ ~~...~~",
            [3, 6],
            [1, 2],
            28,
            crates=[[2, 4], [4, 4]],
            pads=[[1, 2], [5, 2]],
        ),
    ],
}


def project(mode):
    i = MODES.index(mode)
    import json
    from pathlib import Path

    scores = json.loads(Path(__file__).with_name("music.json").read_text())[mode]
    return dict(
        mode=mode,
        title=NAMES[i],
        music=THEMES[i],
        stages=[
            dict(deepcopy(stage), music=score)
            for stage, score in zip(STAGES[mode], scores)
        ],
    )
