# Optional replay in mGBA

This test takes a game built with verification enabled and sends the same recorded buttons to a second emulator. It checks the title, CGB speed flag, both full turns, help screen, final pickup count, gate and restart. The interval counts are measured again. The Python verifier handles the separate pixel comparison.

These commands use Apple Silicon macOS, Clang, CMake and a local [mGBA 0.10.5 source checkout](https://github.com/mgba-emu/mgba/releases/tag/0.10.5). Run them from the Turntable source directory. Set `lib` to your mGBA source directory.

```sh
lib=/path/to/mgba
out=$(mktemp -d)
cmake -S "$lib" -B "$out/core" -DLIBMGBA_ONLY=ON -DM_CORE_GBA=OFF -DM_CORE_GB=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build "$out/core" --parallel 3
clang -O2 -std=c11 -D_DARWIN_C_SOURCE -DBUILD_STATIC -DM_CORE_GB -DUSE_PTHREADS \
  -I"$lib/include" -I"$out/core/include" tests/mgba_probe.c \
  "$out/core/libmgba.a" -framework CoreFoundation -o "$out/mgba-probe"
```

Choose a build directory containing `game.gbc`, `world.json`, `test/buttons.json` and `test/results.json`. You can also generate one from a clean source checkout with the regular Turntable dependencies and GBDK installed.

```sh
python -c 'import sys; from turntable.build import build; from turntable.world import load; build(load("examples/willow.json"), sys.argv[1], verify=True)' "$out/willow"
python tests/mgba_replay.py "$out/mgba-probe" "$out/willow"
```

A successful run prints one JSON record per game. Pass additional build directories after the first to test multiple games. The adapter works on a temporary copy of each ROM and only reads emulated memory. No mGBA files or binaries ship with this code.
