"""Optional local MCP connector. No network listener, device access, or arbitrary path arguments."""

import json
import secrets
from pathlib import Path

from PIL import Image as Picture

from . import __version__, toolchain
from .build import analyze, build
from .compare import compare
from .create import EXAMPLES, LAYOUTS, example, generate
from .pack import pack_view
from .world import WorldError, validate


def edit(world, edits, settings):
    scene = validate(world)
    if not isinstance(settings, dict) or not isinstance(edits, list) or len(edits) > 225:
        raise WorldError("Provide a settings object and up to 225 cell edits")
    for change in edits:
        if not isinstance(change, dict) or set(change) - {"x", "z", "tile", "height"}:
            raise WorldError("Use x, z, tile and/or height in each edit")
        x, z = change.get("x"), change.get("z")
        if not all(type(n) is int and 0 <= n < 15 for n in (x, z)):
            raise WorldError("x and z must be integers from 0 through 14")
        if "height" not in change and "tile" not in change:
            raise WorldError("Supply a tile or height to edit")
        for field, target in (("tile", "map"), ("height", "heights")):
            if field not in change:
                continue
            char = change[field]
            if field == "height":
                if type(char) is not int or not 0 <= char <= 3:
                    raise WorldError("Use an integer height 0–3")
                char = str(char)
            if not isinstance(char, str) or len(char) != 1:
                raise WorldError("Use one tile symbol")
            row = scene[target][z]
            scene[target][z] = row[:x] + char + row[x + 1 :]
    if "map" in settings or "heights" in settings:
        raise WorldError("Use the edits list for changes to map and heights")
    result = {**scene, **settings}
    if settings.get("cinema", False) is None:
        result.pop("cinema", None)
    if settings.get("patrol", False) is None:
        result.pop("patrol", None)
    if settings.get("music", False) is None:
        result.pop("music", None)
    if settings.get("seconds", False) is None:
        result.pop("seconds", None)
    return validate(result)


def make_server(workspace, gbdk=None):
    try:
        from mcp.server.fastmcp import FastMCP, Image
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional connector with python -m pip install '.[mcp]'"
        ) from exc
    root = Path(workspace).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    server = FastMCP(
        "Turntable",
        instructions=(
            "Create original Game Boy Color island games. Start with describe_kit and create_world. "
            "Pass world objects directly, not file paths. Check the map, inspect a preview, build "
            "with controller verification. Return the exact artifact paths and distinguish emulation "
            "from hardware. This server never flashes a device."
        ),
    )
    records = {}
    branches = {}
    recordings = {}
    rounds = {}

    def fresh(label):
        return root / (label + "-" + secrets.token_hex(6))

    def remember(path):
        records[path.name] = path
        return path.name

    def existing(tag):
        if tag not in records:
            raise ValueError("Unknown result. Use an id from this server session")
        path = records[tag]
        if path.resolve() != path or any(p.is_symlink() for p in path.iterdir()):
            raise ValueError("Output path changed since build")
        return path

    @server.tool()
    def describe_kit() -> dict:
        """Report local compiler status, example names, map symbols and limits. No downloads."""
        return {
            "version": __version__,
            "workspace": str(root),
            "playtest": "Call playtest_world for a verified build, visible guide check and GIF. export_clips takes its id or a verified build or journey id. deploy_check performs a local preflight only.",
            "blind": "Call blind_round with two world objects. Give a fresh judge only the judge packet. Use vote_round to record both scores and reveal the order.",
            **toolchain.status(gbdk),
            "examples": list(EXAMPLES),
            "layouts": list(LAYOUTS),
            "adventure": "Use build_adventure for 2 to 5 areas with keepers, pressure plates, patrol combat, weather and battery-backed chapter saves.",
            "journey": "Pass 2–4 world objects to build_journey in order. The 4 MiB ROM uses perspective with 64 views per island for two islands, 32 for three or four. START advances after winning. Left and Right select a chapter on the title. Optional race adds a Select toggle on the title. Supply one time in seconds per untimed island.",
            "scenery": "Use heights for visible relief, a custom story with ending for the ROM, and frequency for a final puzzle. The orbit theme replaces water, towers, pines and cottages with space, dishes, crystals and habitats. Use colors={} to start.",
            "map": "15 rows of 15 chars, x east, z south, zero based. Border water. Heights 0–3, water and bridges 0. Walk changes at most one level.",
            "legend": "~ water, . ground, = trail, + bridge, ^ tree, # rock, T tower, H cottage, @ start, * pickup (1–5), > exit",
            "settings": {
                "title": "1–16 uppercase letters, spaces and digits",
                "theme": ["meadow", "frost", "ember", "orbit"],
                "hero": ["scout", "mage", "bot", "astronaut"],
                "item": ["gem", "star", "key"],
                "rule": ["gather", "sequence", "ferry"],
                "camera": ["perspective", "orthographic"],
                "terrain": "terraced (default) or rolling (perspective with meadow, frost or ember)",
                "cinema": {
                    "example": {
                        "zoom": True,
                        "flight": 1,
                        "orbit": True,
                        "shots": [
                            {"x": 7, "z": 7, "lens": 2, "frames": 145},
                            {"x": 4, "z": 3, "lens": 1, "frames": 68},
                        ],
                    },
                    "rules": "Optional. Requires perspective. zoom enables B+Up/Down, flight is pickups to unlock B+A (0 immediate, null off). Use up to 8 shots. x,z 0–14. lens 0 near, 1 middle, 2 whole island. frames 12–240 per shot. For a full opening spin set orbit=true, start with lens 2 and allow at least 2*views+1 ticks for the first shot. With shots, optional light=dawn or mist reveals daylight over 64 frames. For a circle around a landmark add circle=left or right to a shot. Omit orbit. Allow 2*views+1 frames, plus 48 on later shots. Returns to spawn automatically. In edit_world pass cinema=null to remove.",
                },
                "postcards": "One 160 x 112 illustration per story ending page. Use turntable postcards on PNGs to prepare the data. Requires cinema and a non-orbit theme.",
                "crossings": 'Optional [{"x":7,"z":7,"axis":"x"}] for up to three overpasses on terraced perspective maps. Put = at height 0, x and z 2–12. The deck runs east–west on x or north–south on z. Set both approaches along that axis to walkable tiles at height 2 or 3 and both underpass approaches to 0 or 1. Leave a tile between crossings. Keep patrols off them. You can’t change levels, launch or land there. In edit_world, send tile and height edits together with settings.crossings. Use [] to clear all decks.',
                "tides": 'Optional [{"x":5,"z":7,"bearing":1},{"x":6,"z":7,"bearing":1}] for up to 16 tidal tiles. Use = at height 0. All sandbars emerge together at one bearing (0–3 right quarter turns from start). Adjacent tide tiles are allowed. Leave one landing before a rotating bridge or crossing. Keep patrols off tides. Turn, launch and land on shore. In edit_world use settings.tides=[] to clear.',
                "bridges": "Optional list of {x,z,bearing} on separated + cells. Bearing 0..3 counts right quarter turns from start.",
                "views": [16, 32, 64],
                "music": 'Optional soundtrack. coast, orbit, chase, dusk, lighthouse, off (effects only), or {"backing":"coast","notes":["E4","G4","B4","-","D5","B4","G4","-"]}. Use 8, 16, 32 or 64 notes, C4 to B5 plus E3 B3 F#4 F#5 and - for a rest. Pass music=null in edit_world to follow the theme.',
                "frequency": "Optional final radio puzzle. Use 1 to 5 A/B buttons (A short, B long), or 1 to 5 NESW letters, e.g. WEN. Turn to a heading with B and press A for each letter at the exit.",
                "story": 'Optional in-ROM story object. intro is one page, signals is an array of pages in pickup order (up to item count), ending is an array of up to three pages. A page is an array of exactly two lines, each 1-20 uppercase A-Z, spaces or digits 1-5. For adventures put the ending here. Example: {"intro":["THE MILL IS STILL","FIND THE WIND"],"ending":[["THE SAILS TURN","BREAD FOR EVERYONE"]]}',
                "patrol": "Optional [[x,z],[x,z]] on one level row or column of reachable grass/path. Requires cinema and a safe route around it. Pass patrol=null to remove.",
                "seconds": "Optional time limit from 1 to 255 seconds to reach the exit. Pauses for dialogue, help and radio. In edit_world pass seconds=null to remove.",
                "auto_walk": "boolean",
                "colors": "#RRGGBB overrides for grass, water, path, roof, tree, rock",
            },
        }

    @server.tool()
    def create_world(
        template: str = "moonfall",
        seed: int | None = None,
        title: str | None = None,
        count: int = 3,
        layout: str | None = None,
    ) -> dict:
        """Return a complete editable world. Choose overpass to walk over and under the same spot or lighthouse for scripted zoom, orbiting at three heights and unlockable flight, watch for a patrolling ghost, last-orbit for a space story, moonfall for a raised perspective island, willow, north, cinder or pass a numeric seed for a new layout with count items. With seed, choose layout river (default), crater or causeways. The latter two unlock flight after one pickup."""
        if layout is not None and seed is None:
            raise WorldError("layout requires seed")
        w = (
            example(template)
            if seed is None
            else generate(seed, count=count, layout="river" if layout is None else layout)
        )
        if title is not None:
            w["title"] = title
        return validate(w)

    @server.tool()
    def edit_world(
        world: dict, edits: list[dict] | None = None, settings: dict | None = None
    ) -> dict:
        """Return a new world. Batch cell edits as [{x:4,z:3,tile:"H",height:1}] and optional settings. Move a unique marker by clearing its old cell and setting the new one together."""
        return edit(
            world, edits if edits is not None else [], settings if settings is not None else {}
        )

    @server.tool()
    def check_world(world: dict) -> dict:
        """Check terrain, objectives and height constraints, solve the quest, estimate ROM capacity."""
        return analyze(validate(world))

    @server.tool(structured_output=False)
    def preview_world(world: dict):
        """Render a new offline editor and four actual tile-packed terrain views. No compiler needed."""
        w = validate(world)
        path = fresh("preview")
        info = build(w, path, preview=True)
        montage = Picture.new("RGB", (512, 448))
        for i in range(4):
            view = pack_view(w, i * w["views"] // 4)[1][0]
            montage.paste(view, (256 * (i % 2), 224 * (i // 2)))
        png = path / "views.png"
        montage.save(png)
        return [
            json.dumps(
                {
                    "id": remember(path),
                    "inspector": str(path / "inspector.html"),
                    "world": str(path / "world.json"),
                    "peak_patterns": info["peak_patterns"],
                }
            ),
            Image(path=png),
        ]

    @server.tool(structured_output=False)
    def build_rom(world: dict, verify: bool = True, source: bool = False):
        """Compile a fresh game.gbc with an inspector. By default play the linked ROM to victory, restart, verify both camera turns and return emulator captures."""
        path = fresh("build")
        info = build(validate(world), path, gbdk=gbdk, verify=verify, source=source)
        proof = path / "test/proof.png" if verify else path / "island.png"
        result = {
            "id": remember(path),
            "rom": str(path / "game.gbc"),
            "world": str(path / "world.json"),
            "inspector": str(path / "inspector.html"),
            "report": str(path / "report.json"),
            "proof": str(proof),
            "cartridge": info["rom"],
            "test": info.get("gameplay"),
        }
        if verify:
            recordings[path.name] = path / "test"
        if source:
            result["source"] = str(path / "source")
        images = [Image(path=proof)]
        for name in ("story", "camera"):
            sheet = path / "test" / (name + ".png")
            if sheet.is_file():
                result[name + "_proof"] = str(sheet)
                images.append(Image(path=sheet))
        return [json.dumps(result), *images]

    @server.tool(structured_output=False)
    def build_adventure(worlds: list[dict], quests: list[dict], gift: str = "reach"):
        """Link and play 2 to 5 sequential perspective areas. Use gift heart or reach for the keeper test. Use press_buttons with checkpoint choice to try the other outcome. Use gather, key and no timer or radio code. Each quest can have keeper [x,z], crate and plate [x,z], lift [x,z], guard strength 1 to 5 if a patrol exists, and rain boolean. Use an empty object for a quiet area. MBC5 battery RAM, 8 KiB. Returns a proof from the actual game."""
        from .adventure import build as assemble

        path = fresh("adventure")
        report = assemble({"worlds": worlds, "quests": quests}, path, verify=True, gift=gift)
        recordings[path.name] = path / "test"
        return [
            json.dumps({"id": remember(path), "rom": str(path / "game.gbc"), **report}),
            Image(path=path / "test/proof.png"),
        ]

    @server.tool(structured_output=False)
    def build_journey(worlds: list[dict], race: list[int] | None = None, prize: dict | None = None):
        """Link two to four ordered worlds into a single GBC game. Play every chapter, verify the wrap to chapter one and return the ROM, GIF, report and arrival pictures. Optionally supply race with one time limit in seconds per untimed island. Select on a title toggles race mode. The prize can be a postcard object replacing the last illustration after a complete race. The automatic playthrough checks the story. Use build_rom for interactive tests of an individual chapter."""
        from .journey import journey

        path = fresh("journey")
        report = journey(worlds, path, record=True, race=race, prize=prize)
        result = {
            "id": remember(path),
            "rom": str(path / "game.gbc"),
            "replay": str(path / "playthrough.gif"),
            "report": str(path / "report.json"),
            "worlds": [str(path / f"island-{i + 1}" / "world.json") for i in range(len(worlds))],
            "cartridge": report["rom"],
            "chapters": report["chapters"],
            "guide": report["guide"],
            "views": report["views"],
            "race": report.get("race"),
        }
        return [
            json.dumps(result),
            *[Image(path=path / "test" / f"spawn-{i + 1}.png") for i in range(len(worlds))],
        ]

    @server.tool(structured_output=False)
    def test_rom(build_id: str, guide_turns: int | None = None):
        """Replay a built ROM with screenshots and timing. Set guide_turns to 0–3 for a second run using only the visible directions after that many right turns."""
        if guide_turns is not None and guide_turns not in range(4):
            raise ValueError("guide_turns must be 0, 1, 2 or 3")
        from .playtest import test_build

        path = existing(build_id)
        if not build_id.startswith("build-"):
            raise ValueError("A build id is required")
        dest = fresh("test")
        info = test_build(path, dest)
        recordings[build_id] = dest
        if guide_turns is not None:
            from .lcd import follow

            info["guide"] = follow(path / "game.gbc", dest / "lcd", guide_turns)
        evidence = [json.dumps({"folder": str(dest), **info}), Image(path=dest / "proof.png")]
        if (dest / "story.png").is_file():
            evidence.append(Image(path=dest / "story.png"))
        if (dest / "camera.png").is_file():
            evidence.append(Image(path=dest / "camera.png"))
        return evidence

    @server.tool(structured_output=False)
    def press_buttons(
        build_id: str,
        actions: list[str | dict],
        from_id: str | None = None,
        checkpoint: str | None = None,
    ):
        """Play the actual ROM. Begin at title, or branch from a previous play id with from_id.
        Or give one checkpoint name from test.checkpoints (spawn, bridge-1, pickup-1,
        receiver, ending-1, won) to replay verified inputs to that point, then apply actions.
        With a scripted opening use ["start","a"] to skip. Try "b up", "b down",
        "b a" to fly, "a" to land. Use overview or flight checkpoints when listed.
        Example actions ["start","b right","up",{"buttons":"a","frames":90}].
        Buttons are a b start select up down left right. A tap is 3 frames then 18 released
        (48 for B). Use frames and release to override. [] just inspects. Up to 128 actions
        and 7200 frames including prior actions. Returns the last six screens in reading order."""
        from .pad import normalize, play_inputs

        path = existing(build_id)
        if not build_id.startswith(("build-", "adventure-")):
            raise ValueError("A build id is required")
        prior = []
        if checkpoint is not None and build_id not in recordings:
            raise ValueError("Call test_rom before using checkpoints")
        if from_id is not None:
            if checkpoint is not None:
                raise ValueError("Use checkpoint or from_id, not both")
            if from_id not in branches or branches[from_id][0] != build_id:
                raise ValueError("Choose a previous play id from this build")
            prior, checkpoint = branches[from_id][1:]
        sequence = normalize(prior + actions)
        dest = fresh("play")
        result = play_inputs(
            path, sequence, dest, checkpoint=checkpoint, evidence=recordings.get(build_id)
        )
        branches[dest.name] = (build_id, sequence, checkpoint)
        return [
            json.dumps({"id": dest.name, "folder": str(dest), **result}),
            Image(path=dest / "recent.png"),
        ]

    @server.tool(structured_output=False)
    def compare_builds(before_id: str, after_id: str):
        """Compare two preview or build ids from this session. Returns packed terrain, quest length and measured timing where available."""
        folder = fresh("compare")
        info = compare(existing(before_id), existing(after_id), folder)
        return [json.dumps({"folder": str(folder), **info}), Image(path=folder / "comparison.png")]

    @server.tool(structured_output=False)
    def blind_round(first: dict, second: dict, focus: str, seconds: int = 300, frames: int = 36000):
        """Build and replay two worlds. Give only the packet to a fresh judge. Budget seconds per pair, frames per tape. No model calls."""
        import tempfile

        from .blind import blind
        from .build import dump

        folder = fresh("round")
        with tempfile.TemporaryDirectory(dir=root) as temp:
            files = [Path(temp) / f"{n}.json" for n in (1, 2)]
            for file, world in zip(files, (first, second)):
                dump(file, validate(world))
            result = blind(*files, folder, focus, seconds, frames, inline=True)
        rounds[folder.name] = folder
        return [json.dumps({"id": folder.name, **result}), Image(path=folder / "judge/pair.png")]

    @server.tool()
    def vote_round(round_id: str, a: int, b: int, reason: str, judge: str) -> dict:
        """Record a single human or ai judge's scores (1 to 5), reveal inputs and report a tie or winner."""
        from .blind import vote

        if round_id not in rounds:
            raise ValueError("Use a blind_round id from this session")
        folder = rounds[round_id]
        if folder.resolve() != folder or any(p.is_symlink() for p in folder.rglob("*")):
            raise ValueError("Round paths changed")
        return vote(folder, a, b, reason, judge)

    @server.tool(structured_output=False)
    def playtest_world(world: dict):
        """Build a fresh ROM, test victory and restart, follow the on-screen guide and save a replay."""
        from .handoff import playtest

        path = fresh("build")
        info = playtest(validate(world), path)
        recordings[path.name] = path / "test"
        return [json.dumps({"id": remember(path), **info}), Image(path=path / "test/proof.png")]

    def cartridge_path(build_id):
        path = existing(build_id)
        if not build_id.startswith(("build-", "journey-", "adventure-")) or any(
            p.is_symlink() for p in path.rglob("*")
        ):
            raise ValueError("Choose a verified build or journey id with unchanged files")
        return path

    @server.tool(structured_output=False)
    def export_clips(build_id: str, layout: str = "all"):
        """Export 15-second gameplay MP4s via FFmpeg. Choose horizontal, square, portrait or all."""
        from .clips import clips

        path = fresh("clips")
        source = cartridge_path(build_id)
        tape = source / "test/buttons.json" if build_id.startswith("adventure-") else None
        result = clips(source, path, layout, buttons=tape)
        return [json.dumps(result), *[Image(path=path / item["still"]) for item in result["movies"]]]

    @server.tool()
    def deploy_check(build_id: str) -> dict:
        """Check ROM integrity and replay the guide or Adventure with temporary checkpoint tests. No hardware or user save access."""
        from .handoff import deploy_check as preflight

        return preflight(cartridge_path(build_id))

    return server


def serve(workspace, gbdk):
    make_server(workspace, gbdk).run(transport="stdio")
