"""Record the controller test on the released ROM."""

import json


def replay(folder):
    """Sample the verified controller recording at ten images per second."""
    from .playtest import Controller

    tape = json.loads((folder / "test/buttons.json").read_text())
    r = Controller(folder / "game.gbc")
    frames = []
    try:
        for action in tape:
            remaining = action["frames"]
            while remaining:
                n = min(6 - r.frames % 6, remaining)
                r.act(n, action["buttons"])
                remaining -= n
                if r.frames >= 120 and r.frames % 6 == 0:
                    frames.append(r.snap())
        if r.m[0xC500] != 0 or r.m[0xC51B] != 0:
            raise RuntimeError("Replay did not return to the title")
    finally:
        r.stop()
    frames[0].save(
        folder / "playthrough.gif",
        save_all=True,
        append_images=frames[1:],
        duration=100,
        loop=0,
        optimize=False,
    )
