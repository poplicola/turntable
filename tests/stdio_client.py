"""Check every connector capability over a real child process using the installed MCP SDK."""

import asyncio
import base64
import json
import shutil
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def main(root):
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=False)
    config = StdioServerParameters(
        command=sys.executable, args=["-m", "turntable", "serve", "--workspace", str(root)]
    )
    async with stdio_client(config) as io, ClientSession(*io) as client:
        await client.initialize()
        tools = {n.name for n in (await client.list_tools()).tools}
        tested = set()

        async def call(name, negative=False, **kwargs):
            result = await client.call_tool(name, kwargs)
            assert bool(result.isError) == negative, (name, result.content[0].text)
            if negative:
                print("Rejected", name, result.content[0].text[:100])
                return
            tested.add(name)
            data = result.structuredContent or json.loads(result.content[0].text)
            if name in (
                "preview_world",
                "build_rom",
                "build_adventure",
                "build_journey",
                "test_rom",
                "compare_builds",
                "blind_round",
                "playtest_world",
                "export_clips",
                "press_buttons",
            ):
                image = base64.b64decode(result.content[1].data)
                assert image.startswith(b"\x89PNG")
                if "folder" in data:
                    assert Path(data["folder"]).parent == root
            print("OK", name, flush=True)
            return data

        info = await call("describe_kit")
        assert info["ready"] and info["build_method"] == "bundled"
        assert "crossings" in info["settings"]
        overpass = {
            "title": "TWICE",
            "camera": "perspective",
            "map": ["~" * 15] * 6
            + ["~~~~~~~=~~~~~~~", "~~~~~~@=*=~~~~~", "~~~~~~~>==~~~~~"]
            + ["~" * 15] * 6,
        }
        # The exit below the deck must be reached via the ramp to its east.
        span = await call(
            "edit_world",
            world=overpass,
            edits=[{"x": x, "z": 7, "height": h} for x, h in [(6, 2), (8, 2), (9, 1)]],
            settings={"crossings": [{"x": 7, "z": 7, "axis": "x"}]},
        )
        stats = await call("check_world", world=span)
        assert stats["crossings"] == 1 and stats["shortest_steps"] == 6
        await call("check_world", world={**span, "terrain": "rolling"}, negative=True)
        w = await call("create_world", seed=50, title="WISP WOODS")
        await call("edit_world", world=w, edits=[{"x": 0, "z": 0, "tile": "H"}], negative=True)
        await call("check_world", world={**w, "views": 17}, negative=True)
        w = await call(
            "edit_world", world=w, settings={"rule": "sequence", "hero": "mage", "views": 16}
        )
        await call("check_world", world=w)
        pre = await call("preview_world", world=w)
        game = await call("build_rom", world=w)
        assert game["test"]["won"] and game["test"]["restarted"]
        tag = game["id"]
        await call("test_rom", build_id="../other", negative=True)
        checked = await call("test_rom", build_id=tag, guide_turns=2)
        assert checked["guide"]["won"] and checked["guide"]["turns"] == 2
        assert checked["guide"]["sha256"] == game["test"]["sha256"]
        await call("test_rom", build_id=tag, guide_turns=4, negative=True)
        await call("compare_builds", before_id=pre["id"], after_id=tag)
        spot = await call("press_buttons", build_id=tag, checkpoint="pickup-1", actions=[])
        assert spot["collected"] == 1
        check = await call("press_buttons", build_id=tag, from_id=spot["id"], actions=["select"])
        assert check["collected"] == 1 and check["checkpoint"] == "pickup-1"
        await call("press_buttons", build_id=tag, actions=[], checkpoint="bogus", negative=True)
        await call(
            "press_buttons",
            build_id=tag,
            actions=[],
            checkpoint="spawn",
            from_id=spot["id"],
            negative=True,
        )
        first = await call("press_buttons", build_id=tag, actions=["start", "b right"])
        assert first["scene"] == "play" and first["angle"] == 90
        for key, angle in [("b left", 0), ("b right", 180)]:
            branch = await call("press_buttons", build_id=tag, from_id=first["id"], actions=[key])
            assert branch["angle"] == angle and branch["actions"] == 3
        await call(
            "press_buttons", build_id=tag, actions=[{"buttons": "a", "frames": -1}], negative=True
        )
        await call("press_buttons", build_id=tag, from_id=tag, actions=[], negative=True)
        await call("press_buttons", build_id=tag, actions=["up down"], negative=True)
        assert "lighthouse" in info["examples"] and "cinema" in info["settings"]
        isle = await call("create_world", template="lighthouse")
        classic = await call("edit_world", world=isle, settings={"cinema": None})
        assert "cinema" not in classic
        isle = await call("edit_world", world=isle, settings={"views": 16})
        film = await call("build_rom", world=isle)
        assert film["test"]["camera"]["landed"] and Path(film["camera_proof"]).is_file()
        intro = await call("press_buttons", build_id=film["id"], actions=["start"])
        assert intro["scene"] == "opening" and intro["lens"] == 2
        overview = await call(
            "press_buttons", build_id=film["id"], from_id=intro["id"], actions=["a", "b up", "b up"]
        )
        assert overview["lens"] == 2 and overview["scene"] == "play"
        flight = await call(
            "press_buttons", build_id=film["id"], checkpoint="flight", actions=["b up", "b right"]
        )
        assert flight["flying"] and flight["angle"] == 90 and flight["lens"] == 2
        landed = await call("press_buttons", build_id=film["id"], from_id=flight["id"], actions=["a"])
        assert not landed["flying"] and landed["lens"] == 0
        await call("build_journey", worlds=[isle], negative=True)
        from turntable.create import example

        simple = {**example("willow"), "item": "key", "rule": "gather", "auto_walk": False}
        adv = await call("build_adventure", worlds=[simple, simple], quests=[{}, {}])
        await call("deploy_check", build_id=adv["id"])
        trip = await call("build_journey", worlds=[w, isle])
        assert trip["guide"]["won"] and trip["guide"]["chapters"] == 2
        assert trip["views"] == 64 and len(trip["chapters"]) == 2
        assert all(x["won"] and x["lcd_checked"] for x in trip["chapters"])
        assert Path(trip["rom"]).stat().st_size == 4 * 1024 * 1024
        assert Path(trip["replay"]).read_bytes()[:3] == b"GIF"
        pair = await call("blind_round", first=w, second=isle, focus="Which path reads better?")
        assert Path(pair["packet"], "B.gif").is_file() and "candidates" not in pair
        ballot = {"round_id": pair["id"], "a": 3, "b": 3, "judge": "ai", "reason": "Test tie"}
        await call("vote_round", **{**ballot, "round_id": "../other"}, negative=True)
        choice = await call("vote_round", **ballot)
        assert choice["winner"] == "tie"
        assert {c["title"] for c in choice["candidates"].values()} == {w["title"], isle["title"]}
        await call("vote_round", **ballot, negative=True)
        trial = await call("playtest_world", world=w)
        assert trial["guide_won"] and trial["restarted"]
        ready = await call("deploy_check", build_id=trial["id"])
        assert ready["expectedSha256"] == trial["sha256"] and not ready["written"]
        await call("deploy_check", build_id=pre["id"], negative=True)
        if shutil.which("ffmpeg"):
            films = await call("export_clips", build_id=trip["id"], layout="square")
            assert films["seconds"] == 15 and films["movies"][0]["width"] == 1080
        else:
            await call("export_clips", build_id=trip["id"], negative=True)
            tested.add("export_clips")
        assert tested == tools, tools - tested
        print("PASS", len(tested), "tools")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
