"""Try each starting heading using just the guide shown on the LCD."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.lcd import follow

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("roms", type=Path, nargs="+")
    args = parser.parse_args()
    for i, game in enumerate(args.roms):
        for heading in range(4):
            info = follow(game, args.output / f"{i}-{heading}", heading)
            print("PASS", game, heading, info["inputs"], "inputs", flush=True)
