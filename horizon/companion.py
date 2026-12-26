"""Optional local MCP workbench. Existing CLI projects don't need this server."""

from argparse import ArgumentParser
from base64 import b64decode, b64encode
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from secrets import token_hex
import subprocess
import sys

from consolekit.runs import KEYS, MAX, encode, from_buttons, opening

HERE = Path(__file__).resolve().parent
FAMILIES = (
    "island",
    "quest",
    "flightway",
    "depths",
    "race",
    "gallery",
    "vault",
    "golf",
    "flight",
    "tactics",
    "slide",
)
SOURCES = ("flightway.json", "courses.json", "depths.json", "project.json")


def run(*args, script="workshop.py"):
    # The launcher already has the dependencies. A child isolates CLI logs
    # from the stdio transport. No shell, user-authored scripts or plugins.
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(HERE / script), *map(str, args)],
        cwd=HERE,
        capture_output=True,
        timeout=420,
    )
    if result.returncode:
        log = (result.stdout + result.stderr).decode("utf-8", "replace")
        raise ValueError(log[-1200:].strip())


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


@dataclass
class Cartridge:
    path: Path
    digest: str
    files: dict
    tracks: dict

    def bytes(self):
        if (
            self.path.is_symlink()
            or self.path.resolve() != self.path
            or self.path.stat().st_size > 8388608
        ):
            raise ValueError("Cartridge moved. Make a fresh build.")
        data = self.path.read_bytes()
        if sha256(data).hexdigest() != self.digest:
            raise ValueError("Cartridge changed. Make a fresh build.")
        return data


class Desk:
    """Opaque per-session handles. Edits operate on the captured JSON only."""

    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.games = {}
        self.takes = {}

    def new(self, kind):
        return self.root / (kind + "-" + token_hex(6))

    def game(self, key):
        if key not in self.games:
            raise ValueError("Use a game ID from this session.")
        return self.games[key]

    def register(self, folder, project):
        from fieldwork import resolve

        rom = resolve(project)
        data = rom.read_bytes()
        tracks = {"guide": b64decode(encode(rom, data, "auto"))}
        if intro := opening(data):
            tracks["opening"] = intro
        if (rom.parent / "replay" / "alternate" / "inputs.json").exists():
            tracks["alternate"] = b64decode(encode(rom, data, "alternate"))
        if (project / "maps").is_dir():
            files = sorted((project / "maps").rglob("*.json"))
        else:
            files = [project / key for key in SOURCES if (project / key).is_file()]
        if not files:
            raise ValueError("Missing editable inputs")
        docs = {
            f.relative_to(project).as_posix(): json.loads(f.read_bytes()) for f in files
        }
        digest = sha256(data).hexdigest()
        key = folder.name
        page = folder / "Watch.html"
        if (folder / "Play.html").is_file():
            page = folder / "Play.html"
        else:
            run("play", rom, "--run", "auto", "-o", page)
        review = rom.parent / "design" / "Review.html"
        if not review.is_file():
            run("review", rom, "-o", review.parent)
        if not review.is_file():
            raise ValueError("Missing design review")
        self.games[key] = Cartridge(rom, digest, docs, tracks)
        return dict(
            game_id=key,
            project=str(project),
            rom=str(rom),
            sha256=digest,
            watch=str(page),
            review=str(review),
            sources=list(docs),
            frames={k: len(v) for k, v in tracks.items()},
            verified="PyBoy",
        )

    def example(self, name):
        from fieldkit import GAMES

        names = {g[0].casefold(): g[0] for g in GAMES}
        if not isinstance(name, str) or name.strip().casefold() not in names:
            raise ValueError("Choose " + ", ".join(names.values()))
        folder = self.new("example")
        run("example", names[name.strip().casefold()], "-o", folder)
        return self.register(
            folder, folder / "game" if (folder / "game").is_dir() else folder
        )

    def make(self, premise, game=None, seed=None, count=None):
        if not isinstance(premise, str) or not 1 <= len(premise.strip()) <= 1200:
            raise ValueError("Choose a short premise")
        if game is not None and game not in FAMILIES:
            raise ValueError("Choose " + ", ".join(FAMILIES))
        if seed is not None and (not isinstance(seed, str) or len(seed) > 64):
            raise ValueError("Use a short seed")
        if count is not None and (type(count) is not int or not 1 <= count <= 15):
            raise ValueError("Use 1 to 15")
        folder = self.new("draft")
        folder.mkdir()
        project = folder / "Project"
        extra = []
        if game:
            extra += ["--game", game]
        if seed:
            extra += ["--seed=" + seed]
        if count:
            extra += ["--count", count]
        run("pitch", *extra, "-o", project, "--", premise)
        return self.register(folder, project)

    def edit(self, key, changes):
        game = self.game(key)
        if (
            not isinstance(changes, dict)
            or not changes
            or not changes.keys() <= game.files.keys()
        ):
            raise ValueError(
                "Supply a mapping from listed source names to replacement JSON."
            )
        if len(json.dumps(changes)) > 524288:
            raise ValueError("Edit fewer documents at once")
        folder = self.new("edit")
        folder.mkdir()
        project = folder / "Project"
        files = game.files | changes
        if "project.json" in files:
            source = folder / "input.json"
            write(source, files["project.json"])
            run("build", source, "-o", project, "--no-video", script="arcade.py")
        else:
            for name, value in files.items():
                write(project / name, value)
            if (project / "maps").is_dir():
                run("build", project / "maps")
            else:
                kind = {
                    "depths.json": "depths-build",
                    "flightway.json": "flightway-build",
                    "courses.json": "race-build",
                }
                run(kind[next(iter(files))], project)
        return self.register(folder, project)

    def watch(self, key, route, frame, buttons, save):
        from pyboy import PyBoy
        from PIL import Image, ImageDraw

        game = self.game(key)
        data = game.bytes()
        if route == "boot":
            bits = b""
        elif route in game.tracks:
            bits = game.tracks[route]
        elif route in self.takes and self.takes[route][0] == key:
            bits = self.takes[route][1]
        else:
            raise ValueError("Choose boot, guide or another route on this game.")
        if frame is None:
            frame = len(bits)
        if type(frame) is not int or not 0 <= frame <= len(bits):
            raise ValueError(f"Choose frame 0 to {len(bits)}")
        extra = from_buttons(buttons)
        if len(extra) > 3600:
            raise ValueError("Add up to 3600 frames per call")
        tape = bits[:frame] + extra
        if not 10 <= len(tape) <= MAX:
            raise ValueError("Choose a run between 10 and 300000 frames")
        start = max(1, min(24, len(tape)), len(tape) - 360)
        stops = [round(start + (len(tape) - start) * i / 5) for i in range(6)]
        gb = PyBoy(
            BytesIO(data),
            window="null",
            sound_emulated=False,
            ram_file=BytesIO(bytes([255]) * 8192),
        )
        gb.set_emulation_speed(0)
        sheet = Image.new("RGB", (996, 684), "#101727")
        draw = ImageDraw.Draw(sheet)
        held = 0
        try:
            i = 0
            for j, stop in enumerate(stops):
                while i < stop:
                    mask = tape[i]
                    for k, name in enumerate(KEYS):
                        bit = 1 << k
                        if (mask ^ held) & bit:
                            (gb.button_press if mask & bit else gb.button_release)(name)
                    held = mask
                    end = i + 1
                    while end < stop and tape[end] == mask:
                        end += 1
                    gb.tick(end - i, True, False)
                    i = end
                x, y = 8 + (j % 3) * 330, 6 + (j // 3) * 340
                picture = Image.fromarray(gb.screen.ndarray[:, :, :3]).resize(
                    (320, 288), Image.Resampling.NEAREST
                )
                sheet.paste(picture, (x, y))
                label = (
                    " ".join(name for k, name in enumerate(KEYS) if held & (1 << k))
                    or "idle"
                )
                draw.text(
                    (x, y + 295), f"{stop}   {label}", fill="#82efcc", font_size=17
                )
        finally:
            gb.stop(save=False)
        png = BytesIO()
        sheet.save(png, "PNG")
        report = dict(game_id=key, frames=stops, emulator="PyBoy", last_frame=len(tape))
        if save:
            folder = self.new("take")
            path = folder / "Run.json"
            write(
                path,
                dict(
                    format="Turntable Run 1",
                    sha256=game.digest,
                    frames=len(tape),
                    buttons=b64encode(tape).decode("ascii"),
                ),
            )
            (folder / "Frames.png").write_bytes(png.getvalue())
            run("play", game.path, "--run", path, "-o", folder / "Replay.html")
            self.takes[folder.name] = (key, tape)
            report.update(
                route=folder.name, run=str(path), play=str(folder / "Replay.html")
            )
        return report, png.getvalue()


def server(root):
    from mcp.server.fastmcp import FastMCP, Image

    desk = Desk(root)
    app = FastMCP(
        "Turntable Horizon",
        instructions="Create an original game with make_game, then check the actual frames with play_game. Change a source in a fresh build. Return the ROM, project and playable HTML. Emulated results only. No device or deployment access.",
    )

    @app.tool()
    def make_game(
        premise: str,
        game: str | None = None,
        seed: str | None = None,
        count: int | None = None,
    ) -> dict:
        """Build and play an original Game Boy Color game. Optional game selects island, quest, flightway, depths, race, gallery, vault, golf, flight, tactics or slide. Count means islands for quest, routes for flightway, nights for depths or total stages otherwise. A local keyword router chooses defaults. The project stores the premise."""
        return desk.make(premise, game, seed, count)

    @app.tool()
    def example_game(name: str) -> dict:
        """Build one editable Field Kit example by name. Choose Far Vale, Ice Harbor, Mosswater, Kitefall, Flightway, Wind Atlas, Wakebreak, Mothlight or Bell Hollow. Returns the same handles as make_game, including opening frames when available."""
        return desk.example(name)

    @app.tool()
    def read_game(game_id: str, source: str) -> dict:
        """Read one editable JSON source listed by make_game or example_game. Names refer to this session only."""
        docs = desk.game(game_id).files
        if source not in docs:
            raise ValueError("Choose a listed source")
        return {"source": source, "document": docs[source]}

    @app.tool()
    def edit_game(game_id: str, changes: dict) -> dict:
        """Rebuild a fresh version. Map each listed source name to its complete replacement JSON. Original files stay untouched."""
        return desk.edit(game_id, changes)

    @app.tool()
    def play_game(
        game_id: str,
        route: str = "guide",
        frame: int | None = None,
        buttons: list[dict] | None = None,
        save: bool = False,
    ):
        """Inspect the last six seconds in six pictures. Stop the named route (guide, alternate, opening, boot or saved take) at frame, then append up to 3600 frames as [{"buttons":"b right","frames":60}]. Buttons are a b select start right left up down or empty. Save writes a playable HTML replay, PNG and new route ID."""
        info, png = desk.watch(game_id, route, frame, buttons or [], save)
        return [json.dumps(info), Image(data=png, format="png")]

    @app.tool()
    def blind_games(left_id: str, right_id: str) -> dict:
        """Create a randomized pair of two session builds of the same type. Only send the judge folder to a fresh reviewer."""
        a = desk.game(left_id)
        b = desk.game(right_id)
        if a.digest == b.digest:
            raise ValueError("Both cartridges are identical")
        a.bytes()
        b.bytes()
        folder = desk.new("comparison")
        run("blind", a.path, b.path, "-o", folder)
        return dict(judge=str(folder / "judge"), comparison=str(folder))

    return app


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument(
        "--workspace", type=Path, default=Path.home() / "Turntable Games" / "Horizon"
    )
    try:
        server(cli.parse_args().workspace).run(transport="stdio")
    except ModuleNotFoundError as exc:
        cli.exit(
            1, f"Missing {exc.name}. See COMPANION.md for the optional dependencies.\n"
        )
