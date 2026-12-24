"""Show an off-centre landmark from both sides. Exercise the real VRAM flips."""

import itertools
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from turntable import cinema
from turntable.build import build
from turntable.create import example
from turntable.playtest import Controller
from turntable.world import WorldError, validate


def orbit_world(n):
    w = example("lighthouse")
    w["views"] = n
    w["cinema"]["orbit"] = False
    w["cinema"]["shots"] = [
        {"lens": lens, "circle": direction, "frames": 2 * n + 1 + (48 if j else 0), "x": x, "z": z}
        for j, (lens, direction, x, z) in enumerate(
            [(0, "left", 3, 2), (1, "right", 11, 4), (2, "left", 7, 7), (0, "right", 3, 9)]
        )
    ]
    return validate(w)


@pytest.mark.parametrize("n", [16, 32, 64])
def test_circle_tracks_rotated_anchor(n):
    w = orbit_world(n)
    pages = []
    for a, lens in cinema.lenses(w):
        page = bytearray(6371)
        off = 5632 + 2 * (2 * 15 + 3)
        page[off : off + 2] = bytes((80 + a, 72 + n - a))
        pages.append(bytes(page))
    path = cinema.track(w, pages)
    for tick in range(2 * n + 1):
        code, x, z = path[tick * 3 : tick * 3 + 3]
        a = (-(tick // 2)) % n
        assert cinema.pose(code) == (a, 0)
        assert (x, z) == (a, n - a)
    if shutil.which("node"):
        script = """
        require('./turntable/export.js')
        const w=JSON.parse(process.argv[1])
        const pages=TTExport.lenses(w).map(([a])=>{
          const p=new Uint8Array(6371)
          p.set([80+a,72+w.views-a],5632+2*33)
          return p
        })
        process.stdout.write(Buffer.from(TTExport.track(w,pages)))
        """
        assert path == subprocess.check_output(
            ["node", "-e", script, json.dumps(w)], cwd=Path(__file__).resolve().parents[1]
        )


@pytest.mark.parametrize("change", [{"circle": "cw"}, {"circle": None}, {"frames": 176}])
def test_circle_bad_shot(change):
    w = orbit_world(64)
    w["cinema"]["shots"][1].update(change)
    with pytest.raises(WorldError, match="circle"):
        validate(w)


def test_circle_pages_and_skip(tmp_path):
    w = orbit_world(16)
    dest = tmp_path / "circle"
    qa = build(w, dest, verify=True)["gameplay"]
    assert qa["won"]
    assert qa["camera"]["opening_views"] == 81
    assert abs(qa["camera"]["opening_frames"] - qa["camera"]["opening_ticks"]) <= 2
    for tick in (8, 10, 76, 107, 181, 259):
        r = Controller(dest / "game.gbc")
        try:
            r.act(180)
            r.act(5, "start")
            r.act(tick)
            assert r.m[0xC500] == 4
            r.act(7, "b")
            r.act(12)
            assert r.m[0xC500] == 1 and r.m[0xC514] == r.m[0xC50F] == 0
            assert r.m[0xFF40] & 8 == 0
        finally:
            r.stop()


def test_fastest_push_in_and_pull_back_leave_time_for_vram():
    from itertools import groupby

    for length in range(12, 241):
        w = orbit_world(16)
        w["cinema"]["shots"] = [
            {"x": 7, "z": 7, "frames": length, "lens": lens} for lens in (2, 0, 2)
        ]
        payloads = [bytes(6371)] * len(list(cinema.lenses(w)))
        changes = [(k, len(list(v))) for k, v in groupby(cinema.track(w, payloads)[::3])]
        assert all(ticks >= 2 for _, ticks in changes)
        assert all((a[0] ^ b[0]) & 1 for a, b in itertools.pairwise(changes))
        assert [k for k, _ in changes if k in (0, 8)] == [8, 0, 8, 0]
