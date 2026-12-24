"""Exercise the exported cartridge, including page flips and restart."""

from copy import deepcopy

import numpy as np
import pytest
from PIL import Image, ImageDraw

from turntable import postcards
from turntable.build import build
from turntable.journey import journey
from turntable.lcd import decide, font, hud
from turntable.playtest import Controller
from turntable.world import WorldError, validate


def vignette(tmp_path, views=16):
    pages = []
    for i in range(3):
        path = tmp_path / f"plate-{i}.png"
        art = Image.new("RGB", (160, 112), (32 + i * 32, 88, 192))
        pen = ImageDraw.Draw(art)
        pen.rectangle((0, 0, 159, 111), outline=(248, 232, 200))
        pen.rectangle((8 + 16 * i, 42, 19 + 16 * i, 56), fill=(240, 56, 8))
        art.save(path)
        pages.append(postcards.read_png(path))
    return validate(
        {
            "title": "BELL",
            "map": ["~" * 15] * 7 + ["~~~~~@*>~~~~~~~"] + ["~" * 15] * 7,
            "camera": "perspective",
            "cinema": {"zoom": False},
            "frequency": "AAB",
            "views": views,
            "story": {"ending": [["A", "A"], ["B", "B"], ["C", "C"]]},
            "postcards": pages,
        }
    )


def test_inputs(tmp_path):
    w = vignette(tmp_path)
    assert decide(["SEND THE SIGNAL", "CODE   B", "NEXT   B", "A SHORT   B LONG"]) == "b"
    for error in (
        {"theme": "orbit"},
        {"postcards": []},
        {"frequency": "NAS"},
        {"frequency": "ABABAB"},
    ):
        with pytest.raises(WorldError):
            validate({**w, **error})
    for key, value in (
        ("tiles", ["9" * 20] * 14),
        ("rows", ["?" * 160] * 112),
        ("palettes", [["#FFFFFF"] * 5]),
    ):
        bad = deepcopy(w)
        bad["postcards"][0][key] = value
        with pytest.raises(WorldError):
            validate(bad)
    im = Image.new("RGB", (160, 112))
    for i in range(5):
        im.putpixel((i, 0), (i * 16, 0, 0))
    path = tmp_path / "five.png"
    im.save(path)
    with pytest.raises(WorldError, match="tile"):
        postcards.read_png(path)


def play(controller, tmp_path, prize=False):
    c = controller
    c.act(4, "start")
    c.act(32)
    for _ in range(2):
        c.act(4, "right")
        c.act(25)
    assert c.m[0xC50E] == 1
    c.act(8, "b")
    c.act(10)
    assert c.m[0xC50E] == 1
    assert "STATIC" in hud(c.gb, font())[0]
    for i, button in enumerate("aa"):
        c.act(15, button)
        c.act(15)
        assert c.m[0xC50E] == i + 2
    for j, button in enumerate("baa"):
        c.act(4, button)
        c.act(45)
        expected = np.asarray(Image.open(tmp_path / f"plate-{1 if j == 2 and prize else j}.png"))
        assert c.m[0xC50D] == 6 + j
        np.testing.assert_array_equal(np.asarray(c.snap())[:112], expected)


@pytest.mark.parametrize("views", [16, 32, 64])
def test_illustrated_game(tmp_path, views):
    folder = tmp_path / "game"
    build(vignette(tmp_path, views), folder)
    controller = Controller(folder / "game.gbc")
    try:
        controller.act(220)
        play(controller, tmp_path)
        controller.act(5, "start")
        controller.act(90)
        assert controller.m[0xC500] == 0
    finally:
        controller.stop()


def test_island_selection(tmp_path):
    folder = tmp_path / "chain"
    w = vignette(tmp_path, 32)
    journey([{**w, "title": title} for title in ("LOW", "HALF", "HIGH", "HOME")], folder)
    c = Controller(folder / "game.gbc")
    try:
        c.act(220)
        for button, expected in [("left", 3), ("right", 0), ("right", 1), ("left", 0), ("left", 3)]:
            c.act(65, button)
            c.act(50)
            assert c.m[0xC500] == 0 and c.m[0xC51B] == expected
        play(c, tmp_path)
        c.act(5, "start")
        c.act(90)
        assert c.m[0xC500] == c.m[0xC51B] == 0
    finally:
        c.stop()


def test_race_prize(tmp_path):
    w = vignette(tmp_path)
    dest = tmp_path / "prize"
    with pytest.raises(WorldError, match="prize"):
        journey([w, w], dest, prize=w["postcards"][0])
    prize = w["postcards"][1]
    journey([w, w], dest, race=[20, 20], prize=prize)
    c = Controller(dest / "game.gbc")

    def press(k):
        c.act(4, k)
        c.act(94)

    try:
        c.act(200)
        press("select")
        press("right")
        play(c, tmp_path)  # Choosing the finale alone keeps the original image.
        press("start")
        press("select")
        play(c, tmp_path)
        press("start")
        play(c, tmp_path, prize=True)
    finally:
        c.stop()
