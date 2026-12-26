"""Make a portable starter collection. Every preview comes from a fresh cartridge."""

from pathlib import Path
from html import escape
from shutil import copyfile
from subprocess import run
from sys import executable
from urllib.parse import quote
from zipfile import ZipFile, ZIP_DEFLATED
import tempfile

from PIL import Image

HERE = Path(__file__).resolve().parent
GAMES = [
    (
        "Far Vale",
        "Vale Studio",
        "explore the valley",
        "Collect four stars as a little fox. Turn the valley with B and Left or Right. Hold B and tap Up to see it from above. Vale Studio saves maps for Python.",
        "",
        ["build", "maps"],
    ),
    (
        "Flightway",
        "Flight School",
        "thread the rings",
        "Drag a ring over the canyon. Test the course at full speed.",
        "hangar",
        ["flightway", "game"],
    ),
    (
        "Mosswater",
        "Island Studio",
        "turn the island",
        "Move the keys, draw a new hero and try the longer trail.",
        "coast",
        ["build", "maps"],
    ),
    (
        "Mothlight",
        "Lantern",
        "find the moth",
        "Draw a wall in the dark. Can you still reach the lantern?",
        "lantern",
        ["depths", "game"],
    ),
    (
        "Wakebreak",
        "Water Race",
        "race the river",
        "Bend the river and steer a boat through the gates.",
        "editor",
        ["race", "game"],
    ),
    (
        "Bell Hollow",
        "Make a Game",
        "play nine holes",
        "Make a miniature golf course or mix five games on one cartridge.",
        "maker",
        [
            "pitch",
            "Haunted miniature golf in nine holes",
            "--game",
            "golf",
            "--missions",
            "9",
            "--title",
            "BELL HOLLOW",
            "-o",
            "game",
        ],
    ),
    (
        "Kitefall",
        "Storybook",
        "choose your guide",
        "Write new dialogue for Lark and Rook. Give each guide a different path across five islands.",
        "",
        ["quest", "game", "--terrain", "highlands"],
    ),
    (
        "Wind Atlas",
        "Atlas Studio",
        "fly the bends",
        "Follow a painted river. Change the shoreline, draw a landmark and test the approach.",
        "",
        ["flightway-build", "game"],
    ),
    (
        "Ice Harbor",
        "Frozen Coast",
        "carry the stars",
        "Bring one star at a time back to the dock. Frozen Coast saves maps for Python.",
        "",
        ["build", "maps"],
    ),
]


FLY = "Press A to take off. Steer through the gold rings. Up climbs, Down dives. Hold B to brake before a tight turn or A to boost."
HOW = {
    "Ember Wood": "Find the star beyond the ridge and return to the gate. Hold B and tap Left to spot it. Hold B and tap A to launch. Fly with the arrows and tap A over clear ground to land.",
    "Far Vale": "Bring four stars to the gate. Press Start to land. Walk with the arrows. Hold B and tap Left or Right to turn the view, or tap Up for a higher view. Hold B and tap A to fly. Tap A to land.",
    "Flightway": FLY,
    "Mosswater": "Collect three keys. Press Start, then walk with the arrows. At the first river, hold B and tap Right to line up the bridge. Try Left on the next island.",
    "Mothlight": "Press A to enter. Turn with Left and Right, walk with Up and Down. Face a moth down a clear hall and press A to call it. When the arch glows green, walk through it.",
    "Wakebreak": "Choose a river with Left or Right. Press A to race. Steer between the flags. The arrow points toward the gap. Hold B to brake or A to boost.",
    "Bell Hollow": "Press Start to play. Left and Right aim. Up and Down set the power. Check the green marker, then press A to putt. Hold B and tap Left or Right to rotate.",
    "Kitefall": "Press Start. Hold A to follow the path to Nell, then release and tap A to talk. Choose Lark for extra time or Rook to block a hit. Press A to confirm your guide.",
    "Wind Atlas": FLY,
    "Ice Harbor": "Press Start. Bring one star at a time to the dock. Turn the island with B and Left or Right. Hold B and tap Up to see the whole route.",
}


IDEAS = {
    "Far Vale": "Turn the valley into an autumn wood. Give the fox a gold glider, put one star beyond a ridge and open with a slow sweep toward that star. Show me the best angle to spot it.",
    "Flightway": "Give the last flight a tight slalom and make the missed ring sound different from the boost. Fly all three routes and show me the hardest turn.",
    "Mosswater": "Redraw the hero as a red beetle and move a key so I have to turn the island to see it. Show me that reveal.",
    "Mothlight": "Make a lantern puzzle where I can see the moth through a gap long before I can reach it. Show me the first sighting and the way around.",
    "Wakebreak": "Make a winding night race. Widen the first gate and tuck the last one just beyond a bend. Show me the fastest clean line you can find.",
    "Bell Hollow": "Turn the last three holes into a bank shot challenge. Show me a winning shot on each of them.",
    "Kitefall": "Rename the first island and give the two guides different reasons for coming here. Play both paths and show me where their routes diverge.",
    "Wind Atlas": "Paint a river through a snowy valley. Use a single bright landmark to hint at the next turn. Show me the approach in flight.",
    "Ice Harbor": "Make the harbor feel like sunset. Move one star to a narrow pier. Show me how to get it back to the dock.",
}


def ideas():
    return "".join(
        f'<option data-idea="{escape(IDEAS[name])}">{escape(name)}</option>'
        for name, *_ in GAMES
    )


def introduce(page, name):
    text = page.read_text(encoding="utf-8")
    marker = '<button id="launchROM"'
    tip = '<p style="font-size:19px;color:#fff2cc">' + escape(HOW[name]) + "</p>"
    text = text.replace(marker, tip + marker, 1)
    text = text.replace(
        "<p>Use the on-screen",
        "<p>Choose <strong>Watch run</strong> to see a solution. Press a direction to take over.</p><p>Use the on-screen",
        1,
    )
    page.write_text(text, encoding="utf-8")


def command(work, *args):
    run(
        [executable, "-X", "utf8", str(HERE / "workshop.py"), *args],
        cwd=work,
        check=True,
    )


def preview(rom, path):
    from reel import Camera

    data = rom.read_bytes()
    shots = Camera(data).capture(data)
    frames = [Image.frombytes("RGB", (160, 144), s) for s in shots[120:840:5]]
    frames[62].save(path.with_suffix(".png"))
    frames[0].save(
        path.with_suffix(".gif"),
        save_all=True,
        append_images=frames[1:],
        duration=[80, 80, 90] * 48,
        loop=0,
        disposal=1,
    )


def prepare(work, name, args):
    if args[0] == "build":
        (work / "maps").mkdir()
        if name == "Far Vale":
            copyfile(HERE / "examples" / "far-vale.json", work / "maps" / "1.json")
        elif name == "Ice Harbor":
            copyfile(HERE / "examples" / "ice-harbor.json", work / "maps" / "1.json")
        else:
            for src in (HERE / "mosswater").glob("*.json"):
                copyfile(src, work / "maps" / src.name)
    if name == "Wind Atlas":
        (work / "game").mkdir()
        copyfile(
            HERE / "examples" / "wind-atlas.json", work / "game" / "flightway.json"
        )
    command(work, *args)
    (rom,) = list(work.rglob("*.gbc"))
    return rom, work / "game" if (work / "game").exists() else work


def example(name, folder):
    """Build a named example without rendering the rest of the kit."""
    from consolekit import standalone

    names = {g[0].casefold(): g for g in GAMES}
    if name.strip().casefold() not in names:
        raise ValueError("Choose " + ", ".join(g[0] for g in GAMES))
    name, *_, args = names[name.strip().casefold()]
    folder = folder.resolve()
    folder.mkdir(parents=True)
    rom, project = prepare(folder, name, args)
    standalone(rom, folder / "Play.html", run="auto")
    introduce(folder / "Play.html", name)
    print("Edit", project)
    print("ROM", rom)


def studio(out, tool, title):
    path = out / "Tools" / (title + ".html")
    page = path.read_text(encoding="utf-8")
    page = page.replace(f"<title>{tool} ·", f"<title>{title} ·", 1).replace(
        f"<h1>{tool}</h1>", f"<h1>{title}</h1>", 1
    )
    path.write_text(page, encoding="utf-8")


def sample(work, out, name, args):
    from consolekit import standalone

    rom, src = prepare(work, name, args)
    image = out / "Games" / (name + ".gbc")
    copyfile(rom, image)
    standalone(rom, out / "Play" / (name + ".html"), run="auto")
    introduce(out / "Play" / (name + ".html"), name)
    preview(image, out / "Scenes" / name)
    if name == "Wind Atlas":
        command(
            work, "hangar", "--project", src, "-o", out / "Tools" / "Atlas Studio.html"
        )
        studio(out, "Flight School", "Atlas Studio")
    if name in ("Far Vale", "Ice Harbor"):
        import sculpt
        import json

        sculpt.write(
            out
            / "Tools"
            / ("Vale Studio.html" if name == "Far Vale" else "Frozen Coast.html"),
            json.loads((src / "maps" / "1.json").read_bytes()),
        )
        studio(out, "Terrain", "Vale Studio" if name == "Far Vale" else "Frozen Coast")
    if name == "Kitefall":
        import storybook

        storybook.write(src, out / "Tools" / "Storybook.html", rom.read_bytes())
    sources = [
        f
        for f in src.rglob("*.json")
        if not set(f.relative_to(src).parts)
        & {"builds", "review", "design", "replay", "audio", "recordings"}
        and f.name not in {"checkpoints.json", "inputs.json", "solved.json"}
    ]
    if not sources:
        raise RuntimeError("Missing project for " + name)
    with ZipFile(out / "Projects" / (name + ".zip"), "x", ZIP_DEFLATED) as archive:
        archive.writestr(
            name + "/BUILD.txt",
            f"""Turntable  /  {name}

Put the unzipped {name} folder next to start.py in Horizon.
Run this from the folder containing start.py with Python 3.12.

python3 start.py remix "{name}" -o MyGame

Open MyGame/Play.html and choose Watch run. Take over with an arrow.
Edit the files inside MyGame/Project and use a fresh output folder.

python3 start.py remix MyGame/Project -o SecondTry

The Project ZIP is the original example. Save browser edits inside the editor.
""",
        )
        for f in sorted(sources):
            archive.write(f, Path(name) / f.relative_to(src))


def card(i, game):
    name, editor, tagline, tip, _, _ = game
    path = quote(name)
    button = (
        f'<a class="edit" href="Tools/{quote(editor)}.html">{editor} ↗</a>'
        if editor
        else '<a class="edit" href="#prompt">Make a quest ↓</a>'
    )
    return f"""<article>
    <a class="scene" href="Play/{path}.html" aria-label="Play {name}">
    <img width="160" height="144" src="Scenes/{path}.png" alt="{name} cartridge preview">
    <span>▶ Play</span></a>
    <div class="text"><small>{i:02} / {tagline}</small><h2>{name}</h2><p>{escape(tip)}</p>
    <div class="actions">{button}<a download href="Games/{path}.gbc">.gbc</a>
    <a download href="Projects/{path}.zip">Project</a></div></div></article>"""


def downloads(folder):
    """Local file links can open binary text instead of saving in WebKit.
    Keep inert compressed payloads. Only decode a file on an explicit click.
    """
    from base64 import b64encode
    from gzip import compress

    items = []
    files = [f"Games/{name}.gbc" for name, *_ in GAMES] + [
        f"Projects/{name}.zip" for name, *_ in GAMES
    ]
    for path in files + ["Remix/Ember Wood.gbc", "Remix/Project.zip", "Remix/Run.json"]:
        data = compress((folder / path).read_bytes(), compresslevel=5, mtime=0)
        items.append(
            f'<script type="application/octet-stream" id="data-{quote(path)}">{b64encode(data).decode()}</script>'
        )
    return "".join(items)


def make(folder, short=False):
    folder = folder.resolve()
    folder.mkdir(parents=True)
    for sub in ("Games", "Tools", "Play", "Projects", "Scenes"):
        (folder / sub).mkdir()
    for game in GAMES:
        name, editor, _, _, cmd, args = game
        print("Recording", name, flush=True)
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            sample(work, folder, name, args)
            if cmd:
                output = folder / "Tools" / (editor + ".html")
                command(
                    work,
                    cmd,
                    *([] if cmd == "editor" else ["-o"]),
                    output,
                    *(["--short"] if short and cmd == "maker" else []),
                )
    import ember

    ember.make(folder / "Remix")
    from consolekit import shelf

    shelf(folder / "Player.html")
    command(folder, "sculpt", "-o", "Tools/Terrain.html")
    import album

    album.write(folder)
    copyfile(HERE / "LICENSE", folder / "LICENSE")
    copyfile(HERE / "guide.html", folder / "Guide.html")
    template = (HERE / "fieldkit.html").read_text(encoding="utf-8")
    page = folder / "Start Here.html"
    page.write_text(
        template.replace("<!--downloads-->", downloads(folder))
        .replace("<!--ideas-->", ideas())
        .replace("<!--games-->", "\n".join(card(i, g) for i, g in enumerate(GAMES, 1))),
        encoding="utf-8",
    )
    import kitcheck

    kitcheck.signpost(folder)
    print("Open", page)
