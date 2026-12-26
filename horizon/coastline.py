"""Write editable Highlands islands to a self-contained offline page."""

import base64
from random import Random
import tempfile
import hashlib
import json
from pathlib import Path

from orbit128 import world, cinema
import soundtrack
from channel.editor import audio_kit
from cinematographer import cuts, compressed
from islands import build, B

ROOT = Path(__file__).resolve().parent



def extra_islands(seed,first):
    from maker import surface,lines
    from bank import anchors
    from navigator import audit

    # Three more lands with increasingly long walks. Reuse the same sprite
    # sheet so drawing a character once is enough for the whole cartridge.
    rng=Random(seed)
    for stage,theme,scenery,name,tune,intro,ending in [
        (2,"frost","glacier","FROZEN STEPS","crystal","CROSS THE ICE","THE ICE THAWS"),
        (4,"meadow","tempest","WINDING WOOD","thermals","CROSS THE WOODS","THE MIST LIFTS"),
        (4,"ember","caldera","ASH MOUNTAIN","cinder","CLIMB THE CRATER","THE VALLEY IS SAFE")
    ]:
        choices=[]
        for _ in range(18):
            base,path=surface(rng,stage)
            grid=list("".join(base["map"]))
            ends=sorted(rng.sample(path[1:],4),key=path.index)
            grid[path[0]]="@"
            for cell in ends[:3]:grid[cell]="*"
            grid[ends[-1]]=">"
            base["map"]=lines(grid)
            w=dict(first,**base)
            w.update(theme=theme,scenery=scenery,title=name,colors={},music=dict(theme=tune,frames=15),
                     story=dict(intro=["FIND THREE KEYS",intro],ending=[[ending,"FOLLOW THE LIGHT"]]))
            try:
                w=world.validate(w)
                anchors(w)
                audit(w)
                choices.append(w)
            except ValueError:
                continue
        if not choices:
            raise ValueError("No compatible trail for this seed. Try a different seed.")
        goal={"FROZEN STEPS":33,"WINDING WOOD":40,"ASH MOUNTAIN":48}[name]
        yield min(choices,key=lambda w:abs(len(world.route(w))-goal))


def variant(cache,maps,pages):
    rom=build(maps,ROOT/"island-runtime.json",cache)
    source=[world.load(path) for path in maps]
    save=hashlib.sha256()
    for w in source:
        save.update(json.dumps(dict(w,music="off"),sort_keys=True,separators=(",",":")).encode())
    banks=len(rom)//B
    blocks=[]
    for i in range(0,len(rom),8192):
        page=bytes(rom[i:i+8192])
        if page not in pages:pages[page]=len(pages)
        blocks.append(pages[page])
    return dict(
        movies=cuts(ROOT,rom,source,cache,pages),
        blocks=blocks,
        opening=rom.index(cinema.MAGIC,(banks-2)*B,(banks-1)*B)+12,
        sounds=rom.index(soundtrack.MAGIC,(banks-4)*B,(banks-3)*B)+len(soundtrack.MAGIC),
        atlas=rom.index(b"TTATLAS0",(banks-6)*B,(banks-5)*B)+8,
        art=rom.index(world.ART_MAGIC,0,B)+len(world.ART_MAGIC)+21,
        save=rom.index(save.digest()[:8],(banks-6)*B,(banks-5)*B),
    )


def package(cache=None,seed=411):
    cache=cache or ROOT/".cache"/"coast"
    maps=[ROOT/"mosswater"/f"{i}.json" for i in (1,2)]
    source=[world.load(path) for path in maps]
    source.extend(extra_islands(seed,source[0]))
    for w in source:
        if (
            w["rule"] != "gather"
            or w.get("medal") != "shortest"
            or w.get("crossings")
            or w.get("patrol")
            or w.get("tides")
            or w.get("tram")
            or w.get("encounter")
            or w["cinema"]["shots"]
            or len(world.targets(w)) != 4
        ):
            raise ValueError("The island editor needs three-key hikes")
    pages={}
    profiles={}
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(2,6):
            if i>2:
                path=Path(tmp)/f"{i}.json"
                path.write_text(json.dumps(source[i-1]),encoding="utf-8")
                maps.append(path)
            profiles[i]=variant(cache,maps,pages)
    audio = audio_kit()
    audio["islandScores"] = [
        base64.b64encode(b"".join(
            soundtrack.compile_track("auto", soundtrack.island_theme(w,i,0), v)
            for v in range(256)
        )).decode() for i,w in enumerate(source)
    ]
    return dict(maps=source,profiles=profiles,pages=[compressed(p) for p in pages],
                sky=base64.b64encode(b"".join(soundtrack.compile_track("auto","thermals",v) for v in range(256))).decode(),audio=audio)

def write(out,seed=411):
    if out.exists():
        raise FileExistsError("Choose a new filename for Island Studio.")
    data = json.dumps(package(seed=seed), ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    text = (ROOT / "coastline.html").read_text(encoding="utf-8")
    text = text.replace(
        "/*player*/", (ROOT / "channel" / "score.js").read_text(encoding="utf-8")
    )
    for filename in ("walk.js", "look.js", "film.js", "hike.js", "studio.js"):
        text = text.replace(
            "/*" + filename + "*/",
            (ROOT / "coastline" / filename).read_text(encoding="utf-8"),
        )
    out.parent.mkdir(exist_ok=True, parents=True)
    with out.open("x", encoding="utf-8") as f:
        from consolekit import inject
        text = inject(text,'<button id="save">',"""async()=>{
            endWalk();endSpin();stopMovie();stopSong();
            return makeRom(rom,copy(levels))
        }""")
        f.write(text.replace("/*islands*/", data))
    print("Open", out.resolve())


def read_project(project):
    """Read an Island Studio save without changing the user's project."""
    if project.stat().st_size > 262144:
        raise ValueError("The project must fit in 256 KiB")
    doc = json.loads(project.read_text(encoding="utf-8"))
    if not isinstance(doc, list) or not 2 <= len(doc) <= 5:
        raise ValueError("Open a project with two to five islands saved in Island Studio.")
    if not all(isinstance(w, dict) and "map" in w for w in doc):
        raise ValueError("Choose a project saved by Island Studio.")
    for w in doc:
        world.validate(w)
    return doc


def restore(project, folder):
    if folder.exists():
        raise FileExistsError("Choose a new project folder")
    maps = [world.validate(w) for w in read_project(project)]
    dest = folder / "maps"
    dest.mkdir(parents=True)
    for i, w in enumerate(maps, 1):
        (dest / f"{i}.json").write_text(
            json.dumps(w, indent=2) + "\n", encoding="utf-8"
        )
    return dest
