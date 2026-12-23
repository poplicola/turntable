"""Check every connector capability over a real child process using the installed MCP SDK."""

import asyncio
import base64
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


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
            if name in ("preview_world", "build_rom", "test_rom", "compare_builds", "press_buttons"):
                image = base64.b64decode(result.content[1].data)
                assert image.startswith(b"\x89PNG")
                if "folder" in data:
                    assert Path(data["folder"]).parent == root
            print("OK", name, flush=True)
            return data

        info = await call("describe_kit")
        assert info["ready"] and info["build_method"] == "bundled"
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
        assert tested == tools, tools - tested
        print("PASS", len(tested), "tools")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
