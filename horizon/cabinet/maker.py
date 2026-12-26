"""Pack pre-rendered terrain and verified examples for the offline maker."""
import base64
import gzip
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from orbit128.cartridge import NOTICE
from .board_sound import board_sound
from .build import ROOT, build, check
from .editor import template
from .places import dress, PLACES
from .remix import series
from .replay import verify
from .stages import MODES


def picture(image):
    buf=BytesIO()
    image.crop((0,0,160,112)).save(buf,"PNG")
    return base64.b64encode(buf.getvalue()).decode()


def bake(cache,seed,short):
    for place in PLACES:
        for mode in MODES:
            game=series(mode,3 if short else 15,seed)
            dress(game,place,seed)
            boards=check([game])
            data=build(boards,cache)
            with TemporaryDirectory() as td:
                run=verify(data,boards,Path(td),compact=True)
                first=next(im for im,r in zip(run.shots,run.markers) if r["label"]==game["stages"][0]["name"])
                yield dict(game=game,image=picture(first),rom=base64.b64encode(gzip.compress(data,compresslevel=3,mtime=0)).decode())
            print(place,mode,len(boards),"stages verified",flush=True)


def pack(sets):
    pool=[item["game"] for item in sets]
    _,shell=template(pool)
    data=(ROOT/"maker.html").read_text(encoding="utf-8")
    for key,text in [
        ("__SKELETON__",shell),
        ("__LOGIC__",(ROOT/"rules.js").read_text(encoding="utf-8")),
        ("__ASSEMBLY__",(ROOT/"sequence.js").read_text(encoding="utf-8")),
        ("__SOUND__",board_sound(pool)),
        ("__NOTICE__",str(len(NOTICE))),
        ("__POOL__",json.dumps(sets,separators=(",",":")).replace("<","\\u003c")),
    ]:
        if data.count(key)!=1:
            raise ValueError(f"Missing maker field {key}")
        data=data.replace(key,text)
    return data


def write(out,seed,short):
    if out.exists():
        raise FileExistsError("Choose a new filename for the maker.")
    if not str(seed).strip():
        raise ValueError("Choose a seed for the boards.")
    out.parent.mkdir(parents=True,exist_ok=True)
    payload=pack(list(bake(ROOT.parent/".cache"/"cabinet",seed,short)))
    with out.open("x",encoding="utf-8") as f:
        f.write(payload)
    print("Open",out.resolve())
