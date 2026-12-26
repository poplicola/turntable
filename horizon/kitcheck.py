"""Check that each kit download belongs to the same build as its player."""

from base64 import b64decode, b64encode
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import gzip
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from PIL import Image

import cartcheck
import consolekit
import fieldkit
import remix


def expected():
    import ember

    import album

    yield from (f"Music/{name}.html" for name in album.names())
    yield from ("Remix/" + f for f in ember.FILES)
    yield from (
        "Guide.html",
        "Start Here.html",
        "Player.html",
        "Tools/Terrain.html",
        "Music/Sound.html",
        "LICENSE",
    )
    for name, editor, *_ in fieldkit.GAMES:
        yield f"Games/{name}.gbc"
        yield f"Play/{name}.html"
        yield f"Projects/{name}.zip"
        yield f"Scenes/{name}.gif"
        yield f"Scenes/{name}.png"
        yield f"Tools/{editor}.html"


def inventory(root):
    hashes = {}
    for rel in expected():
        f = root / rel
        if not f.resolve().is_relative_to(root.resolve()) or not f.is_file():
            raise ValueError(f"Missing kit file {rel}")
        hashes[rel] = sha256(f.read_bytes()).hexdigest()
    return hashes


def signpost(root):
    with (root / "Files.json").open("x", encoding="utf-8") as f:
        json.dump(inventory(root), f, indent=2, sort_keys=True)
        f.write("\n")


class Links(HTMLParser):
    def __init__(self, paths):
        super().__init__()
        self.paths = paths
        self.seen = set()

    def handle_starttag(self, tag, attrs):
        target = dict(attrs).get("href" if tag == "a" else "src")
        if target and not target.startswith("#"):
            rel = unquote(target.split("#", 1)[0])
            if rel not in self.paths:
                raise ValueError("Unexpected kit link " + target)
            self.seen.add(rel)


def tape(page, image):
    payload = re.search(r"/\*startGame\*/[^;]*?decode\('([A-Za-z0-9+/=]+)'\)", page)
    buttons = re.search(r"/\*demostart\*/\"([A-Za-z0-9+/=]+)\"/\*demoend\*/", page)
    if not payload or not buttons:
        raise ValueError("Player or button recording missing")
    try:
        with gzip.GzipFile(fileobj=BytesIO(b64decode(payload[1], validate=True))) as f:
            if f.read(len(image) + 1) != image:
                raise ValueError("The player contains a different cartridge")
    except (OSError, EOFError) as exc:
        raise ValueError("Damaged cartridge in player") from exc
    if b64encode((consolekit.HERE / "source.zip").read_bytes()).decode() not in page:
        raise ValueError("Missing player source or different player version")
    result = b64decode(buttons[1], validate=True)
    if not 10 <= len(result) <= 300000:
        raise ValueError("Check run length")
    return result


def verify(root, quick=False):
    from consolekit.runs import encode

    root = root.resolve()
    paths = inventory(root)
    if paths != json.loads((root / "Files.json").read_bytes()):
        raise ValueError("Kit file list or contents changed. Check Files.json.")
    import ember

    ember.verify(root / "Remix", quick)
    home = (root / "Start Here.html").read_text(encoding="utf-8")
    payloads = re.findall(
        r'<script type="application/octet-stream" id="data-([^"]+)">([^<]*)</script>',
        home,
    )
    expected_files = {key for key in paths if key.endswith((".json", ".gbc", ".zip"))}
    if (
        len(payloads) != len(expected_files)
        or {unquote(key) for key, _ in payloads} != expected_files
    ):
        raise ValueError("Unexpected download list")
    for key, raw in payloads:
        asset = root / unquote(key)
        with gzip.GzipFile(fileobj=BytesIO(b64decode(raw, validate=True))) as stream:
            if stream.read(asset.stat().st_size + 1) != asset.read_bytes():
                raise ValueError("Download and kit file differ for " + key)
    links = Links(paths)
    for name in ("Start Here.html", "Guide.html"):
        links.feed((root / name).read_text(encoding="utf-8"))
    for name, editor, *_ in fieldkit.GAMES:
        for rel in (
            f"Games/{name}.gbc",
            f"Play/{name}.html",
            f"Projects/{name}.zip",
            f"Tools/{editor}.html",
        ):
            if rel not in links.seen:
                raise ValueError("Missing link for " + rel)
        rom = root / "Games" / (name + ".gbc")
        image = rom.read_bytes()
        cartcheck.identify(image)
        src = root / "Projects" / (name + ".zip")
        remix.read(src)
        for ext in (".gif", ".png"):
            with Image.open(root / "Scenes" / (name + ext)) as im:
                if im.size != (160, 144) or (ext == ".gif" and not im.is_animated):
                    raise ValueError("Check the preview for " + name)
                im.verify()
        page = (root / "Play" / (name + ".html")).read_text(encoding="utf-8")
        bits = tape(page, image)
        if not quick:
            from consolekit.runs import opening

            intro = opening(image)
            found = re.findall(r'id="watchIntro" data-intro="([^"]+)"', page)
            if found != ([b64encode(intro).decode()] if intro else []):
                raise ValueError("Opening does not match the cartridge for " + name)
            with TemporaryDirectory() as d:
                result = remix.build(src, Path(d) / "Game")
                if result.read_bytes() != image:
                    raise ValueError("Project and ROM disagree for " + name)
                if encode(result, image, "auto") != b64encode(bits).decode():
                    raise ValueError("Player and fresh replay disagree for " + name)
        print("Checked", name, len(bits), "frames", flush=True)
    print(
        "Checked",
        len(paths),
        "kit files.",
        "Rebuild skipped." if quick else "Rebuilt every project and matched all runs.",
    )
