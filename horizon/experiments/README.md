# Four experiments you can repeat

Try these from the Horizon directory with the [usual tools](../README.md). The scenery test needs a C++17 compiler. All four run on your computer without a cartridge or a game save. The [Skyway exporter](../skyway/README.md) now includes the steady scenery option and the two sprite fixes tested here.

    python3 experiments/scenery.py
    python3 start.py skyway skyway/sunspire.json --preview SunspireTest
    python3 experiments/sprites.py SunspireTest
    python3 experiments/ghost.py
    python3 experiments/turns.py

Use a fresh folder for SunspireTest. If you already have a preview of the original Sunspire course, pass that directory to sprites.py instead.

## How steady is the coast?

[Retro 3D Ridge](https://github.com/monteslu/retro-3d-ridge/blob/main/src/gbc.js) made me curious about spending more tiles on shorelines. Giving the waterline extra weight improved the edge but made still pixels change color more often.

[The second approach](fit.cpp) tries each pattern with all eight palettes and both flip flags. It favors exact colors and rewards a steady color wherever the original drawing stays still. [The comparison](scenery.py) picks a sequence of pages. It keeps the old page whenever the new one would raise total color error or put more pixels off target. Each choice still uses 176 tile slots and 3,968 bytes of graphics.

On the original Sunspire path, 904 of 1,080 views improved. Color error fell 15.0%, error at the waterline fell 24.3% and unwanted color changes fell 12.6%. The test prints the count of off-target pixels and the 95th percentile of per-view error too. It hashes the chosen graphics in view order, excluding the palette and object records.

The reference SHA-256 is `2ca635b9b9406a9a3b0f7bda5e056e36713b77572c21bcdda8e346e97b978128`. Platform differences in rendering can change individual pixels. Use `--scenery steady` to preview or build with the same fitting code. Both the preview reader and the CGB display handle tile flips.

## Where can a sprite disappear?

[The model](sprites.py) counts objects on each scanline at all 80 plane heights. It uses a crowded ring and the maximum score display. With the original sprite positions it finds possible overflows at views 395, 753 and 837, counting from one. Hiding the center star when its center is above row 16 fixes the first one.

For the other two, the model moves both exhaust sprites down one pixel. Moving the dots up one row inside the tile preserves their screen positions. That combination peaks at ten objects on a line and leaves room for a ghost in the flight area. [Lamplit’s padding experiment](https://github.com/locke-explorations/lamplit/pull/21) suggested the approach. Both changes are in the cartridge reader. The replay checks run in emulators. A physical cartridge check is still open.

## How small is a ghost?

[Tidal Redline](https://github.com/chrisbremmer/tidal-redline/blob/main/src/ghost.c) records positions. Skyway knows the camera path, so [the codec](ghost.py) only needs steering. Each two-byte block holds five pairs of directions or a run of 6 to 260 equal inputs. Sunspire needs at most 432 bytes before a header. The test covers all 59,049 literal blocks and 2,295 run codes. It uses trusted input and leaves the save format alone.

## Which turns look better?

[The Mothlight comparison](turns.py) repeats the choice of camera offsets from the recorded measurements in full.jsonl and lite.jsonl. Each row describes one turn. Each lighting condition has five choices, each with five errors and a count of distinct poses. The errors measure the whole image, center, edges, changes between frames and largest jump, in that order.

A choice must keep all eleven poses distinct and match or beat the existing turn on every measure under every recorded light. That changed 203 of 372 turns in the 8 MiB edition and 293 in the 4 MiB edition. At dusk, center error fell 7.3% and 4.4% respectively. The script reports percentage reductions. The measurements let you check the selection without distributing either game.
