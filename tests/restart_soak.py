"""Play a verified game repeatedly in one emulator session. Test slow readers too."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.playtest import Controller, verify_build
from turntable.world import cells


def run(folder, cycles, out):
    out.mkdir(parents=True, exist_ok=False)
    w, _, _ = verify_build(folder)
    terrain = cells(w)
    start = terrain.index("@")
    ship = terrain.index(">")
    won = (1 << terrain.count("*")) - 1
    log = json.loads((folder / "test/buttons.json").read_text())
    expected_pages = set(range(1, 1 + len(w.get("story", {}).get("signals", [])))) | set(
        range(6, 6 + len(w.get("story", {}).get("ending", [])))
    )
    r = Controller(folder / "game.gbc")
    m = r.m
    try:
        for k in range(cycles):
            pages = set()
            for i, c in enumerate(log):
                r.act(c["frames"], c["buttons"])
                if m[0xC50D] and expected_pages:
                    pages.add(m[0xC50D])
                if i == 0:
                    if k % 16 == 0:
                        r.act(300 + k % 32)
                    assert m[0xC500:0xC504] == [0, start, 0, 0]
                if i == 2:
                    assert m[0xC500:0xC504] == [1, start, 0, 0]
                if k % 47 == 0 and m[0xC50D] and not c["buttons"]:
                    r.act(350)
                if i == len(log) - 3:
                    if k % 16 == 0:
                        r.act(1200)
                    assert m[0xC500:0xC502] == [2, ship]
                    assert m[0xC503] == won and not m[0xC50C]
            assert pages == expected_pages, (pages, expected_pages)
            assert m[0xC500:0xC504] == [0, start, 0, 0]
            assert not any(m[0xC50A:0xC50F])
            assert m[0xFF4D] & 128
            r.log.clear()
            if k % 32 == 0 or k + 1 == cycles:
                print(w["title"], k + 1, "cycles", r.frames, "frames", flush=True)
        report = {
            "title": w["title"],
            "frames": r.frames,
            "cycles": cycles,
            "rom": json.loads((folder / "report.json").read_text())["rom"]["sha256"],
        }
        (out / "pass.json").write_text(json.dumps(report, indent=2))
    except Exception:
        r.snap().save(out / "failure.png")
        print("Failure", k, i, r.frames, m[0xC500:0xC50F], flush=True)
        raise
    finally:
        r.stop()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--cycles", type=int, default=100)
    a = p.parse_args()
    run(a.build, a.cycles, a.output)
