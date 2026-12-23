"""Optional local MCP connector. No network listener, device access, or arbitrary path arguments."""

import json
import secrets
from pathlib import Path

from PIL import Image as Picture

from . import __version__, toolchain
from .build import analyze, build
from .compare import compare
from .create import EXAMPLES, example, generate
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
            **toolchain.status(gbdk),
            "examples": list(EXAMPLES),
            "adventure": "Use heights for visible relief, a custom story with ending for the ROM, and frequency for a final puzzle. The orbit theme replaces water, towers, pines and cottages with space, dishes, crystals and habitats. Use colors={} to start.",
            "map": "15 rows of 15 chars, x east, z south, zero based. Border water. Heights 0–3, water and bridges 0. Walk changes at most one level.",
            "legend": "~ water, . ground, = trail, + bridge, ^ tree, # rock, T tower, H cottage, @ start, * pickup (1–5), > exit",
            "settings": {
                "title": "1–16 uppercase letters, spaces and digits",
                "theme": ["meadow", "frost", "ember", "orbit"],
                "hero": ["scout", "mage", "bot", "astronaut"],
                "item": ["gem", "star", "key"],
                "rule": ["gather", "sequence", "ferry"],
                "camera": ["perspective", "orthographic"],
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
                    "rules": "Optional. Requires perspective. zoom enables B+Up/Down, flight is pickups to unlock B+A (0 immediate, null off). Use up to 8 shots. x,z 0–14. lens 0 near, 1 middle, 2 whole island. frames 12–240 per shot. For a full opening spin set orbit=true, start with lens 2 and allow at least 2*views+1 ticks for the first shot. Returns to spawn automatically. In edit_world pass cinema=null to remove.",
                },
                "bridges": "Optional list of {x,z,bearing} on separated + cells. Bearing 0..3 counts right quarter turns from start.",
                "views": [16, 32, 64],
                "frequency": "Optional final radio puzzle. 1 to 5 NESW letters, e.g. WEN. Turn to a heading with B and press A for each letter at the exit.",
                "story": 'Optional in-ROM story object. intro is one page, signals is an array of pages in pickup order (up to item count), ending is an array of up to three pages. A page is an array of exactly two lines, each 1-20 uppercase A-Z, spaces or digits 1-5. For adventures put the ending here. Example: {"intro":["THE MILL IS STILL","FIND THE WIND"],"ending":[["THE SAILS TURN","BREAD FOR EVERYONE"]]}',
                "seconds": "Optional time limit from 1 to 255 seconds to reach the exit. Pauses for dialogue, help and radio. In edit_world pass seconds=null to remove.",
                "auto_walk": "boolean",
                "colors": "#RRGGBB overrides for grass, water, path, roof, tree, rock",
            },
        }

    @server.tool()
    def create_world(
        template: str = "moonfall", seed: int | None = None, title: str | None = None, count: int = 3
    ) -> dict:
        """Return a complete editable world. Choose lighthouse for scripted zoom, orbiting at three heights and unlockable flight, last-orbit for a space story, moonfall for a raised perspective island, willow, north, cinder or pass a numeric seed for a new layout with count items."""
        w = example(template) if seed is None else generate(seed, count=count)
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
        if not build_id.startswith("build-"):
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

    return server


def serve(workspace, gbdk):
    make_server(workspace, gbdk).run(transport="stdio")
