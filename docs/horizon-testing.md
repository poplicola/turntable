# What I checked in the Pocket Worlds preview

I wanted an answer to two questions. Does the picture hold together when you turn? And can you still finish a game after you change the map?

## Turning the camera

I ran Highwater and 42 generated campaigns through the [render benchmark](../horizon/tests/render_benchmark.py). Each campaign has five islands. The benchmark looks at the start position on each one and skips the four compass stops. That leaves 26,660 moving views.

Both versions get the same art, palette, camera path and 47 banks per island. The first uses a fixed allowance of 96 local tiles. The second reuses tiles between views and borrows space for up to 112 local tiles when the view allows it. This comparison isolates the packing change.

| Across 43 campaigns | Fixed | Packed |
| --- | ---: | ---: |
| Pixels that flash when the intended color stays the same | 3.78% | 3.26% |
| Average color error per channel, out of 255 | 5.65 | 5.14 |
| Pixels off by more than 64 in any channel | 4.73% | 4.21% |

I counted a flash when the displayed color changed by at least 64 in any channel between neighboring views, even though the original pixels matched at Game Boy Color precision. The flash rate fell in all 43 campaigns. You can still see some flicker.

The camera test drives the cartridge in PyBoy. A full ground turn took 135 frames for 128 views on each island in Highwater and Below the Light, in both directions. Pocket Worlds took two frames per measured step on all 15 boards. Those numbers describe the camera, not the speed of a Python build.

## Try it yourself

Run these from [horizon](../horizon/) in a Python 3.12 environment with the [requirements](../horizon/requirements.txt) installed.

    python3 tests/render_benchmark.py
    python3 start.py pitch "Project test" --arc beacon --seed 833 --missions 15 --maps-only -o Beacon
    python3 tests/render_benchmark.py Beacon/maps/1.json Beacon/maps/2.json Beacon/maps/3.json Beacon/maps/4.json Beacon/maps/5.json

The first command checks Highwater. For the other 42 I used each of the seven [story templates](../horizon/PLAYTEST.md) with seeds 833, 12094, 220110, 420530, 9921453 and 561021. Pick a new folder each time.

## Playing through

The [soak test](../horizon/tests/soak.py) builds games from short prompts, plays through each cartridge and compares the review to the ROM. Try a short run first.

    python3 tests/soak.py --game golf --turns --keep Trial
    python3 tests/soak.py --rounds 15 --seed 261225 --turns

The longer run cleared 1,682 stages across 210 builds. I also checked the browser and Python solvers on 76,800 boards. Two of the harder battles hit the browser's search limit on the first pass. The comparison now passes for all five types of board. There's a [regression test](../horizon/tests/test_battle_route.py) for one of those battles.

These are emulator and software checks. I haven't tested this preview on a handheld. If you're trying it on hardware, include the ROM filename, the island or stage and what you pressed in your [bug report](https://github.com/poplicola/turntable/issues).

## Where the emulators differed

I played the same recorded inputs in PyBoy and mGBA on another 210 island campaigns. I skipped startup and compared each frame with the closest match within four frames. Of 1,939,849 comparisons, 369 differed across 38 campaigns. Most differences appeared in the opening walk. Shifting the first movement input by a single frame in either direction resolved the opening differences in the 28 cases I checked. I kept the original counts above.

I checked the result at each of the 1,554 mission clears and compared the save records at the end of each run. They matched. The four included sample games also matched on every frame checked after alignment. The comparison used a separate local mGBA test program. The kit's built-in playtest uses PyBoy.
