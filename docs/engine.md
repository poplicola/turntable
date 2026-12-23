# Inside the cartridge

Turntable's input is a 15 × 15 map and an optional height grid. The camera circles the center at a fixed tilt. At build time the renderer projects terrain slices, draws landmarks in depth order and calculates a screen anchor for every square at every angle. Each projection covers 256 × 224 pixels. In play, the view scrolls over that background. The last 16 pixels of the 160 × 144 screen show instructions.

With `"camera": "perspective"`, a point at depth d toward the camera scales by 18 / (18 − d). The renderer samples each terrace at that depth, draws its exposed edges and hides parts of landmarks behind nearer ground. A rock on level 3 becomes a peak. The moon and hills move at different rates as you turn. The hero, gate and pickups use three sizes. The renderer can hide four or six lower rows behind nearer terrain while keeping the hero visible. Their feet follow the projected terrain. Maps without a camera field keep the original orthographic projection.

Each 8 × 8 terrain tile picks one of seven four-color palettes. The eighth palette is for text. The packer reuses identical and flipped tiles. A view gets 240 terrain patterns. If it needs more, the packer fits less common patterns to existing ones. Tight groups of trees, speckled paths and thin diagonals can lose detail. Turn the camera before you judge the result. The reported color error compares the projected terrain with the packed view, without sprites.

## Layout

The cartridge uses a fixed code bank and one 16 KiB switchable bank for each view. MBC5 sizes round up to a power of two. The 16, 32 and 64 view games use 512 KiB, 1 MiB and 2 MiB respectively.

| Offset in a view bank | Bytes | Data |
| --- | ---: | --- |
| 0 | 3,840 | Two-bit tile patterns |
| 3,840 | 896 | Tile IDs |
| 4,736 | 896 | Palette, flip and VRAM bank attributes |
| 5,632 | 450 | Foot positions for 225 map squares |
| 6,082 | 64 | Color data |
| 6,146 | 225 | Sprite size and foreground clipping by cell |

## Rotating bridges

Paint a bridge in Map editor and set **Bridge visible at**. Shift-click an existing bridge to change it. All angles is the default. For a bridge at column 4, row 5 that opens after one right turn, add `"bridges":[{"x":4,"z":5,"bearing":1}]` to the map. Coordinates start at zero. Bearings 0 through 3 correspond to 0°, 90°, 180° and 270°. Leave a landing between these bridges so there's room to turn. In play, finish crossing before turning again.

The cartridge stores a rotating bridge as 4 plus the bearing in the height table. It treats those entries as level zero when walking. The route file lists steps in map coordinates. The verified controller recording in test/buttons.json includes turns and screen-relative movement.

The browser and the Python builder use the same linked code banks. Both fill in the quest record, terrain banks, cartridge title, attribution and checksums. The runtime uses CGB double speed and transfers tiles into the inactive page using vertical and horizontal blanking. The D-pad changes orientation at quarter turns. Projections have discrete angles. Adding views makes a full turn take longer.

## Change the runtime

The C sources are in runtime/. For a standalone C project with the world compiled into it, install GBDK 2020 yourself or use the optional downloader. It checks the release archive against the digest in turntable/gbdk.json.

```sh
turntable setup
turntable build examples/north.json --source --verify -o native
```

If GBDK_HOME points elsewhere, pass `--gbdk` with the folder containing bin/lcc. Run the command in native/source/build.txt from that directory with the same compiler on your path. This build compiles the game settings into C. Its binary can differ from the editor export, which uses the bundled runtime.

After changing C or header files in a source checkout, use `python -m turntable` there to pick up your changes. The builder detects stale linked banks. It then needs a local compiler for ROMs, and the editor can still export JSON. To regenerate linked banks, use GBDK 4.6.0 and a fresh output path.

```sh
python tools/link.py --gbdk /path/to/gbdk -o kernels-next.json
```

Review the result and keep a backup before replacing turntable/kernels.json. Run the tests again after that change. The browser renderer and packer live alongside their Python counterparts. If you change the data format, update both.

## Verify changes

From the checkout with Python 3.11+ in a virtual environment, run the commands below. For the browser test, install Playwright and Chromium separately in your Node development environment. Set TURNTABLE_BROWSER=chrome to use an installed Chrome.

```sh
python -m pip install ".[mcp,test]"
python -m pytest
python tests/stdio_client.py connector-run
python tests/runtime_matrix.py matrix-run
python tests/walk_all.py camera-run
python tests/gauntlet.py varied-run --count 30
python -m turntable build examples/willow.json -o browser-game --verify
node tests/browser.cjs browser-game/inspector.html downloads-run
python tests/verify_downloads.py downloads-run
```

See [the second-emulator replay](../tests/MGBA.md) to check the same inputs in mGBA.

The verifier checks the ROM and world against their build report. It opens help, turns in both directions and compares the visible terrain against decoded cartridge data while masking sprites. It walks a shortest solution using D-pad inputs, reaches the win screen and restarts. The guide may choose a different route. For a specific issue, use `turntable pad` to capture screens after your own button sequence.

Emulator results don't establish physical cartridge compatibility. Test on the intended hardware before promising a hardware release.

## Story and receiver

The fixed bank record starts with `TTABLE02`. Its first 1,613 bytes hold game settings and routes. The next 385 hold the space flag, a six-byte terminated compass code, and nine 42-byte text pages. Each page has two terminated strings of up to 20 characters. Page zero is the opening, pages 1–5 are pickup messages and 6–8 are ending pages. Omitting the story keeps the default instructions. Old JSON maps still build.

The Orbit theme uses the second sprite bank for the capsule and pulse. The first sound channel plays action cues and the second plays the opening phrase and receiver notes. The browser shows a simulation. Use the ROM to hear the music and see the final camera movement.

The read-only emulator probes at C50D and C50E report the active story page and one-based receiver position. Zero means inactive. The controller tests advance the game through its normal buttons. A verified build includes test/checkpoints.json and test/buttons.json. Story games also include test/story.png with spoilers.

For a longer check of a new build, run `python tests/restart_soak.py orbit repeated --cycles 100`. The folder named orbit needs a verified ROM. `python tests/transmission_matrix.py cases --count 360` generates games across two projections, three view counts, three quest rules, five pickup counts and four ending lengths. Pass `--probe` with an mGBA probe for a second replay. See tests/MGBA.md.

## Can someone follow the directions on screen?

Try `turntable guide orbit/game.gbc --turns 1 -o reader`. The reader identifies letters on the bottom rows of the emulated LCD using the kit’s font. It presses Start, turns right once, follows Select directions and reads the receiver prompts. The ROM is the only game file it needs. The reader never asks for the route, player position or camera angle.

Open `reader/guide.json` for the inputs and text. The last screen is `end.png` on success or `stuck.png` if the reader loses the trail. A run stops after 1,600 inputs. Use `python tests/read_lcd.py readings orbit/game.gbc` for all four starting directions. This checks the guide on a Turntable 1.3 cartridge. A human still needs to judge whether the hints are easy to find and the puzzles are fun.
