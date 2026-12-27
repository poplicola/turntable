"""Island carving desk with optional live rendering on the user's own machine."""

from pathlib import Path
from json import dumps
import secrets
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def page(live=False):
    import json

    example = json.loads((ROOT / "examples" / "far-vale.json").read_bytes())
    data = {key: example[key] for key in ("art", "colors")}
    return (
        (HERE / "studio.html")
        .read_text(encoding="utf-8")
        .replace("/*workbench*/", (HERE / "tools.js").read_text(encoding="utf-8"))
        .replace("/*connected*/", dumps(live))
        .replace("/*vale*/null", dumps(data).replace("<", r"\u003c"))
    )


def write(path, initial=None):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8") as handle:
        html = page()
        if initial is not None:
            check(initial)
            html = html.replace(
                "/*initial*/",
                "restore(" + dumps(initial).replace("<", r"\u003c") + ");",
            )
        handle.write(html)
    print("Open", path.resolve())


def check(source):
    """Refuse non-studio fields before rendering any request."""
    import re
    from orbit128 import world
    from bank import anchors

    if not isinstance(source, dict) or set(source) - {
        "title",
        "map",
        "heights",
        "rule",
        "theme",
        "terrain",
        "shading",
        "waterfalls",
        "water_motion",
        "landmarks",
        "music",
        "item",
        "reflections",
        "cutaway",
        "camera",
        "views",
        "auto_walk",
        "cinema",
        "hero",
        "medal",
        "art",
        "colors",
        "scenery",
        "framing",
        "story",
    }:
        raise ValueError("Choose a map exported from the terrain editor.")
    for k in ("title", "theme", "terrain", "music", "rule", "hero", "item"):
        if not isinstance(source.get(k), str):
            raise ValueError("Check " + k)
    if not re.fullmatch(r"[A-Z1-5 ]{1,16}", source["title"]):
        raise ValueError("Use letters A–Z, spaces and 1–5 in the title.")
    if source["theme"] not in ("meadow", "ember", "frost"):
        raise ValueError("Choose a landscape theme")
    if source["terrain"] not in ("highlands", "rolling", "terraced"):
        raise ValueError("Choose a terrain type")
    if (
        source.get("camera") != "perspective"
        or source.get("views") != 128
        or type(source.get("auto_walk")) is not bool
    ):
        raise ValueError("Use the 128 view walking camera")
    if source.get("medal") not in (None, "shortest", "land"):
        raise ValueError("Choose a shortest path or landing medal")
    for key in ("map", "heights"):
        rows = source.get(key)
        if (
            not isinstance(rows, list)
            or len(rows) != 15
            or any(not isinstance(row, str) or len(row) != 15 for row in rows)
        ):
            raise ValueError("Use 15 rows and 15 columns")
    if any(c not in "~.=+T^H*>@" for c in "".join(source["map"])):
        raise ValueError("This editor only supports the field brushes")
    cinema = source.get("cinema")
    if (
        not isinstance(cinema, dict)
        or cinema.get("flight") not in (None, 0)
        or not isinstance(cinema.get("shots"), list)
        or len(cinema["shots"]) > 3
    ):
        raise ValueError("Choose a Terrain opening with up to three shots")
    w = world.validate(source)
    anchors(w)
    return w


def view(data):
    from orbit128.render import render
    from orbit128 import world
    from io import BytesIO
    from PIL import Image
    import base64

    w = check(data.get("world"))
    angle = data.get("angle")
    lens = data.get("lens")
    if (
        type(angle) is not int
        or angle not in range(128)
        or type(lens) is not int
        or lens not in range(3)
    ):
        raise ValueError("Choose a view from the dial")
    im, xy = render(w, angle, lens=lens)
    if not isinstance(im, Image.Image):
        im = Image.fromarray(im)
    image = BytesIO()
    im.save(image, format="PNG", compress_level=1)
    grid = world.cells(w)
    markers = [
        dict(x=int(x), y=int(y), cell=i)
        for i, (x, y) in enumerate(xy)
        if grid[i] in "*>@"
    ]
    return dict(
        image=base64.b64encode(image.getvalue()).decode("ascii"), markers=markers
    )


def project(data, root):
    import quest

    levels = data.get("worlds") if isinstance(data, dict) else None
    if not isinstance(levels, list) or not 1 <= len(levels) <= 5:
        raise ValueError("Choose one to five islands")
    for w in levels:
        check(w)
    maps = root / "maps"
    maps.mkdir(parents=True)
    for i, w in enumerate(levels, 1):
        (maps / f"{i}.json").write_text(dumps(w, indent=2) + "\n", encoding="utf-8")
    if len(levels) > 1:
        quest.attach(maps)
    return maps


def build(data, root):
    from workshop import compile_game
    from consolekit import standalone
    import storybook

    maps = project(data, root)
    rom = compile_game(maps, root / "builds", ROOT / "island-runtime.json", True)
    pages = {"url": root / "Play.html"}
    standalone(rom, pages["url"], run="auto")
    if (maps / storybook.BOOK).exists():
        pages.update(second=root / "Other guide.html", story=root / "Storybook.html")
        standalone(rom, pages["second"], run="alternate")
        storybook.write(maps, pages["story"], rom.read_bytes())
    return rom, pages


def restore(path, out):
    import json

    if out.exists():
        raise FileExistsError("Choose a new output folder")
    if path.stat().st_size > 65536:
        raise ValueError("Choose a smaller Terrain project")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("format") != "Turntable Terrain 1":
        data = {"worlds": [data]}
    _, pages = build(data, out)
    for file in pages.values():
        print("Open", file.resolve())


def serve(open_browser=True):
    """A short-lived loopback session. No directory serving or user-supplied paths."""
    from http.server import HTTPServer, BaseHTTPRequestHandler
    import time, json, webbrowser

    routes = {}
    key = "/" + secrets.token_hex(24) + "/"
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def setup(self):
                super().setup()
                self.connection.settimeout(12)

            def send(self, body, mime="application/json", code=200):
                self.send_response(code)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Frame-Options", "SAMEORIGIN")
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self):
                if self.headers.get("Host") != authority:
                    return self.send_error(404)
                if self.path == key:
                    return self.send(page(True).encode(), "text/html; charset=utf-8")
                if self.path in routes:
                    return self.send(
                        routes[self.path].read_bytes(), "text/html; charset=utf-8"
                    )
                self.send_error(404)

            def do_POST(self):
                if (
                    self.headers.get("Host") != authority
                    or self.headers.get("Origin") != origin
                    or self.headers.get("Content-Type") != "application/json"
                    or self.path not in (key + "render", key + "build", key + "close")
                ):
                    return self.send_error(403)
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= 65536:
                        return self.send_error(413)
                    body = json.loads(self.rfile.read(size))
                    if not isinstance(body, dict):
                        raise ValueError("Send a map")
                    if self.path.endswith("close"):
                        server.closing = True
                        return self.send(b"{}")
                    if self.path.endswith("build"):
                        from hashlib import sha256

                        draft = root / secrets.token_hex(8)
                        if "world" in body:
                            body = {"worlds": [body["world"]]}
                        rom, pages = build(body, draft)
                        sha = sha256(rom.read_bytes()).hexdigest()
                        result = dict(sha256=sha)
                        for name, file in pages.items():
                            path = key + sha + name + ".html"
                            routes[path] = file
                            result[name] = path
                    else:
                        result = view(body)
                    self.send(json.dumps(result).encode())
                except (
                    IndexError,
                    KeyError,
                    ValueError,
                    OSError,
                    TypeError,
                    RecursionError,
                    RuntimeError,
                ) as exc:
                    self.send(json.dumps(dict(error=str(exc))).encode(), code=400)

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            authority = "127.0.0.1:" + str(server.server_port)
            origin = "http://" + authority
            url = origin + key
            server.closing = False
            server.timeout = 2
            last = time.monotonic()

            def idle():
                if time.monotonic() - last > 3600:
                    server.closing = True

            server.handle_timeout = idle

            def active():
                nonlocal last
                last = time.monotonic()

            Handler.log_request = lambda *a, **kw: active()
            print("Open", url, flush=True)
            print(
                "Use End session or Ctrl+C to close. Save your map first.", flush=True
            )
            if open_browser:
                webbrowser.open(url)
            try:
                while not server.closing:
                    server.handle_request()
            except KeyboardInterrupt:
                pass
