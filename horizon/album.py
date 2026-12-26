"""A sound desk for each sample, generated directly from its project."""

from html import escape
from urllib.parse import quote

import fieldkit
import remix
import scorecopy
import studio


def names():
    yield from (g[0] for g in fieldkit.GAMES)
    yield "Ember Wood"


def write(folder):
    out = folder / "Music"
    out.mkdir()
    cards = []
    for name in names():
        extra = name == "Ember Wood"
        src = "Remix/Project.zip" if extra else f"Projects/{name}.zip"
        cover = "Remix/Ridge.png" if extra else f"Scenes/{name}.png"
        _, docs = remix.read(folder / src)
        kit = scorecopy.collect(docs)
        kit["example"] = {"name": name, "source": src}
        with (out / (name + ".html")).open("x", encoding="utf-8") as page:
            page.write(studio.editor(kit))
        total = len(kit["tracks"])
        cards.append(
            f'<a href="{quote(name)}.html"><img src="../{quote(cover)}" alt="" width="160" height="144"><b>{escape(name)}</b><span>{total} track{"s" if total != 1 else ""} ↗</span></a>'
        )
    template = (fieldkit.HERE / "album.html").read_text(encoding="utf-8")
    with (out / "Sound.html").open("x", encoding="utf-8") as index:
        index.write(template.replace("<!--games-->", "\n".join(cards)))
