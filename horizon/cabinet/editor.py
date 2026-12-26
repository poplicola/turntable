"""Write a portable board editor. Each view in it comes from the finished cartridge."""

import base64
import gzip
import json
from pathlib import Path

from .board_sound import board_sound
from .build import background, grade

ROOT = Path(__file__).parent


def write(out, rom, games):
    # Recover the ungraded palette for pre-styled stages only. The editor
    # reads every other palette straight from the embedded cartridge.
    bases = {}
    n = 0
    for game in games:
        for i, stage in enumerate(game["stages"]):
            mood = stage.get("mood", "original")
            if mood != "original":
                raw = background(
                    game["mode"], stage.get("variation", i), stage.get("place")
                )
                start = 0x9000 + 64 * n
                if grade(raw, mood) != rom[start : start + 56]:
                    raise ValueError("Stage palette does not match cartridge")
                bases[n] = list(raw)
            n += 1
    content, shell = template(games)
    payload = base64.b64encode(gzip.compress(rom, compresslevel=6, mtime=0)).decode()
    model = json.dumps(games, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    for key, value in [
        ("__SKELETON__", shell),
        ("__ROM__", payload),
        ("__MODEL__", model),
        ("__BASES__", json.dumps(bases)),
    ]:
        assert content.count(key) == 1
        content = content.replace(key, value)
    with out.open("x", encoding="utf-8") as f:
        f.write(content)


def template(games):
    content = (ROOT / "table.html").read_text(encoding="utf-8")
    from orbit128.cartridge import NOTICE

    content = content.replace(
        "__ARRANGE__",
        (ROOT / "sequence.js").read_text() + "\n" + (ROOT / "arrange.js").read_text(),
    ).replace("__NOTICE__", str(len(NOTICE)))
    for key, value in [
        ("__LOGIC__", (ROOT / "rules.js").read_text()),
        (
            "__PLAY__",
            board_sound(games) + "\n" + (ROOT / "play.js").read_text(encoding="utf-8"),
        ),
    ]:
        assert content.count(key) == 1
        content = content.replace(key, value)
    from consolekit import inject
    content = inject(content,'<button id="save" class="primary"',"""()=>{
        if(entries.some((e,i)=>!solutions[i]))throw Error('Solve every stage first.');
        endPreview();stopSound();
        return cartridge(rom,games,bases,BoardSound.track);
    }""")
    shell = base64.b64encode(gzip.compress(content.encode(), mtime=0)).decode()
    return content, shell
