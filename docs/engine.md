# Inside the cartridge

Turntable's input is a 15 × 15 map and an optional height grid. The camera circles the center at a fixed tilt for each lens. At build time the renderer projects terrain slices, draws landmarks in depth order and calculates a screen anchor for every square at every angle. Each projection covers 256 × 224 pixels. In play, the view scrolls over that background. The last 16 pixels of the 160 × 144 screen show instructions.

With `"camera": "perspective"` at ground level, a point at depth d toward the camera scales by 18 / (18 − d). The renderer samples each terrace at that depth, draws its exposed edges and hides parts of landmarks behind nearer ground. A rock on level 3 becomes a peak. The moon and hills move at different rates as you turn. The hero, gate and pickups use three sizes. The renderer can hide four or six lower rows behind nearer terrain while keeping the hero visible. Their feet follow the projected terrain. Maps without a camera field keep the original orthographic projection.

Each 8 × 8 terrain tile picks one of seven four-color palettes. The eighth palette is for text. The packer reuses identical and flipped tiles. A view gets 240 terrain patterns. If it needs more, the packer fits less common patterns to existing ones. Tight groups of trees, speckled paths and thin diagonals can lose detail. Turn the camera before you judge the result. The reported color error compares the projected terrain with the packed view, without sprites.

## Time trials

Set **Time limit (seconds)** in Map editor or add `"seconds": 45` beside the title in your JSON. Choose 1–255 whole seconds. Leave the field blank in the editor or omit it in JSON for an untimed game. You can also start a race with `turntable new race.json --seed 24 --seconds 45 --no-auto-walk`.

The clock starts when you take control. Collect the pickups and reach the exit before zero. Every 60 display frames cost one second, including time spent standing still, zooming, turning and flying. The opening, help screen, pickup messages and final radio puzzle pause the clock. The digits turn red and a beep sounds each second from five down to one. Press Start after a timeout to return to the title. In the browser simulation, use R to reset.

The controller replay takes a walking route. For short races, it skips the extra camera exercises to save time. Check `skipped_camera_checks` and `seconds_left` in test/results.json. The visible guide can take a longer route, so try both before you settle on a limit. Probe C515 reports the remaining seconds. Scene 5 means time ran out.

## Camera moves

Add `cinema` to a perspective world. The following is a complete settings object for that field.

```json
{
  "zoom": true,
  "orbit": true,
  "flight": 1,
  "shots": [
    {"x": 7, "z": 7, "lens": 2, "frames": 145},
    {"x": 3, "z": 2, "lens": 1, "frames": 72},
    {"x": 9, "z": 8, "lens": 0, "frames": 60}
  ]
}
```

- Use up to eight shots. The first holds its position or circles the island. Each later shot sets the destination and travel time. The last move takes 48 ticks to reach the starting square at ground level. Leave shots empty to start in play.
- X and Z count from 0 to 14. Lens 0 is ground, 1 is survey and 2 is sky. Sky always frames the whole island. Each move takes 12–240 ticks, about 60 ticks per second. A new projection takes two frames to load. The game borrows the extra frame from a hold when it can. Fast moves can run longer on the ROM.
- Set `orbit` to true for one full rotation in the first shot. Start with lens 2 and allow at least 33, 65 or 129 ticks for 16, 32 or 64 views. Without this option, shots face north.
- Manual `zoom` defaults to true. Hold B and tap Up or Down between steps. The camera stays put while crossing a rotating bridge. Set `flight` to the number of pickups needed to launch. Zero allows an immediate takeoff. Null or omission disables flight.
- B and A launch the glider. The D-pad flies over any terrain. Use B and Up or Down for the two flight heights even when ground zoom is off. Press A to land on connected ground, a trail or the starting square. Pickups and exits activate only on foot. The solver still requires a walking route.

Ground, survey and sky use camera distances of 18, 25 and 36 map units. There are six extra projections along each compass direction to smooth the zoom. The builder samples the height map again at each step. It precomputes a smoothstep camera path with integer arithmetic. The handheld streams the views and controls the crop, characters and input. The browser previews the same script.

## Layout

The cartridge uses a fixed code bank and one 16 KiB switchable bank for each view. MBC5 sizes round up to a power of two. A 16, 32 or 64 view game uses 512 KiB, 1 MiB or 2 MiB respectively without `cinema`. With it, the game uses 2 MiB, 2 MiB or 4 MiB for 72, 120 or 216 projections. The penultimate bank contains the sprite loader and camera data. Its `TTFILM01` record holds zoom and flight settings, a 16-bit tick count, 225 landing flags and three bytes per tick for projection and scroll X/Y. Codes 0–7 select north-facing zoom steps. Codes 8 and above select sky bearings starting at north. The final bank holds the license.

| Offset in a view bank | Bytes | Data |
| --- | ---: | --- |
| 0 | 3,840 | Two-bit tile patterns |
| 3,840 | 896 | Tile IDs |
| 4,736 | 896 | Palette, flip and VRAM bank attributes |
| 5,632 | 450 | Foot positions for 225 map squares |
| 6,082 | 64 | Color data |
| 6,146 | 225 | Sprite size and foreground clipping by cell |

The fixed bank's `TTABLE03` record stores six routes of 57 bytes each starting at offset 263. Each byte holds four two-bit directions, lowest bits first. Byte 605 holds the time limit, with zero for untimed play. The story starts at 606. The clock uses three sprites in slots 10 through 12, leaving the background tile budget unchanged.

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
python -m turntable build examples/lighthouse.json -o beacon --verify
node tests/studio-camera.cjs beacon camera-browser
python tests/flight_sweep.py beacon flight-run
python tests/transmission_matrix.py cameras --cinema --count 45
```

See [the second-emulator replay](../tests/MGBA.md) to check the same inputs in mGBA.

The verifier checks the ROM and world against their build report. It opens help, turns in both directions and compares the visible terrain against decoded cartridge data while masking sprites. It walks a shortest solution using D-pad inputs, reaches the win screen and restarts. The guide may choose a different route. For a specific issue, use `turntable pad` to capture screens after your own button sequence.

Emulator results don't establish physical cartridge compatibility. Test on the intended hardware before promising a hardware release.

For games with a camera script, `test/camera.png` shows emulator captures. The verifier checks each projection change in the opening against the visible terrain, then tries manual zoom and a takeoff and landing when the route allows. Check `test/results.json` for the checks completed. The optional flight sweep visits every square at both heights in Beacon Isle.

Read-only probes for camera games are C50F for zoom grade (four steps per lens), C510 for airborne, C511 for the target grade, C512–C513 for the script cursor and C514 for the opening angle. Scene 4 means an opening is playing.

## Story and receiver

The fixed bank record starts with `TTABLE02`. Its first 1,613 bytes hold game settings and routes. The next 385 hold the space flag, a six-byte terminated compass code, and nine 42-byte text pages. Each page has two terminated strings of up to 20 characters. Page zero is the opening, pages 1–5 are pickup messages and 6–8 are ending pages. Omitting the story keeps the default instructions. Old JSON maps still build.

The Orbit theme uses the second sprite bank for the capsule and pulse. Every ROM plays a looping score from the title through gameplay. Pulse 1 handles action cues. Pulse 2 plays the island or Orbit melody and occasional chimes. The wave channel plays triangle bass and the noise channel adds percussion. The sequencer advances every 12 VBlanks, including during camera moves. The browser shows a simulation. Use the ROM to hear the music and see the final camera movement.

The read-only emulator probes at C50D and C50E report the active story page and one-based receiver position. Zero means inactive. The controller tests advance the game through its normal buttons. A verified build includes test/checkpoints.json and test/buttons.json. Story games also include test/story.png with spoilers.

For a longer check of a new build, run `python tests/restart_soak.py orbit repeated --cycles 100`. The folder named orbit needs a verified ROM. `python tests/transmission_matrix.py cases --count 360` generates games across two projections, three view counts, three quest rules, five pickup counts and four ending lengths. Pass `--probe` with an mGBA probe for a second replay. See tests/MGBA.md.

## Can someone follow the directions on screen?

Try `turntable guide orbit/game.gbc --turns 1 -o reader`. The reader identifies letters on the bottom rows of the emulated LCD using the kit’s font. It presses Start, turns right once, follows Select directions and reads the receiver prompts. The ROM is the only game file it needs. The reader never asks for the route, player position or camera angle.

Open `reader/guide.json` for the inputs and text. The last screen is `end.png` on success or `stuck.png` if the reader loses the trail. A run stops after 1,600 inputs. Use `python tests/read_lcd.py readings orbit/game.gbc` for all four starting directions. This checks the guide on a Turntable cartridge. A human still needs to judge whether the hints are easy to find and the puzzles are fun.
