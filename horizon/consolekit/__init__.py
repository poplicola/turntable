"""The optional emulator and its rebuildable source travel with the HTML only."""

import base64
import gzip
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def b64(b):
    return base64.b64encode(b).decode("ascii")


def wrapper():
    return (HERE / "standalone.html").read_text(encoding="utf-8")


def player(create, demo=None):
    script = (HERE / "player.js").read_text(encoding="utf-8")
    for token, value in {
        "timeline": (HERE / "timeline.js").read_text(encoding="utf-8"),
        "demo": json.dumps(demo),
        "device": (HERE / "device.js").read_text(encoding="utf-8"),
        "ui": json.dumps((HERE / "pad.html").read_text(encoding="utf-8")).replace(
            "<", r"\u003c"
        ),
        "creator": create,
        "progress": (HERE / "progress.js").read_text(encoding="utf-8"),
        "controller": (HERE / "gamepad.js").read_text(encoding="utf-8"),
        "wrapper": json.dumps(wrapper()).replace("<", r"\u003c"),
        "core": b64((HERE / "handheld.wasm").read_bytes()),
        "source": b64((HERE / "source.zip").read_bytes()),
    }.items():
        script = script.replace("/*" + token + "*/", value)
    return script


def inject(html, marker, create):
    if html.count(marker) != 1 or html.count("</script></html>") != 1:
        raise ValueError("Player insertion point is missing")
    script = player(create)
    return html.replace(
        marker, '<button id="launchROM" type="button">Play cartridge</button>' + marker
    ).replace(
        "</script></html>", "</script>\n<script>\n" + script + "\n</script></html>"
    )


def standalone(rom, out=None, *, run=None):
    if (
        rom.suffix.lower() not in (".gbc", ".gb")
        or not 32768 <= rom.stat().st_size <= 8388608
    ):
        raise ValueError("Choose a Turntable game file up to 8 MiB")
    image = rom.read_bytes()
    if image[328] > 8 or (32768 << image[328]) != len(image):
        raise ValueError("Incomplete cartridge image")
    if (sum(image[308:334]) + 25) & 255 or (
        sum(image) - sum(image[334:336])
    ) & 65535 != int.from_bytes(image[334:336], "big"):
        raise ValueError("Check the file. Its cartridge checksum does not match.")
    out = out or rom.with_name(rom.stem + " - Play.html")
    page = wrapper()
    name = "".join(
        c for c in image[308:323].decode("ascii", "ignore") if c.isprintable()
    ).strip()
    page = page.replace("{{name}}", escape(name or "Turntable"))
    if image[0x4028:0x4030] == b"RESCUE01":
        page = page.replace('id="rescueHelp" hidden', 'id="rescueHelp"')
    payload = b64(gzip.compress(image, mtime=0, compresslevel=5))
    factory = (
        """async()=>{
        const stream=new Blob([decode('%s')]).stream().pipeThrough(new DecompressionStream('gzip'));
        return new Uint8Array(await new Response(stream).arrayBuffer());
    }"""
        % payload
    )
    demo = None
    if run is not None:
        from .runs import encode

        demo = encode(rom, image, run)
    if run in ("auto", "alternate"):
        from .runs import opening

        if intro := opening(image):
            marker = '<button id="downloadCartridge"'
            page = page.replace(
                marker,
                f'<button id="watchIntro" data-intro="{b64(intro)}">Watch intro</button>'
                + marker,
            )
    elif run == "opening":
        page = page.replace("Watch run", "Watch intro")
    page = page.replace("/*gamecode*/", player(factory, demo))
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8") as opened:
        opened.write(page)
    print("Open", out.resolve())


def shelf(path):
    """Open a developer's exported cartridge locally without a command line."""
    page = wrapper().replace("{{name}}", "Open a cartridge")
    start = page.index('<button id="launchROM"')
    end = page.index("<p>Use the on-screen", start)
    page = (
        page[:start]
        + """<p>Choose your own Turntable game or drop it here. Your file stays on this computer.</p>
<button id="romChoice">Choose .gbc</button><input type="file" hidden accept=".gbc,.gb" id="romFile">
<button id="launchROM" disabled>Play cartridge</button>
<p id="choiceStatus" role="status">Try one of the games in the Games folder.</p>
<style>#launchROM:disabled{opacity:.45;cursor:default}#choiceStatus{overflow-wrap:anywhere}</style>
"""
        + page[end:]
    )
    local = (HERE / "shelf.js").read_text(encoding="utf-8")
    # Keep the chooser out of the reusable player. Saved pages should
    # contain the selected cartridge, never the chooser or a local path.
    page = page.replace(
        "<script>/*gamecode*/",
        "<script>" + local + "</script><script>" + player("async()=>image"),
    )
    with path.open("x", encoding="utf-8") as handle:
        handle.write(page)
