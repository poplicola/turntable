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
- Set `orbit` to true for one full rotation in the first shot. Start with lens 2 and allow at least 33, 65 or 129 ticks for 16, 32 or 64 views. A shot with `circle` can orbit a landmark. Other shots face north.
- Manual `zoom` defaults to true. Hold B and tap Up or Down between steps. The camera stays put while crossing a rotating bridge. Set `flight` to the number of pickups needed to launch. Zero allows an immediate takeoff. Null or omission disables flight.
- B and A launch the glider. The D-pad flies over any terrain. Use B and Up or Down for the two flight heights even when ground zoom is off. Press A to land on connected ground, a trail or the starting square. Pickups and exits activate only on foot. The solver still requires a walking route.

Ground, survey and sky use camera distances of 18, 25 and 36 map units. There are six extra projections along each compass direction to smooth the zoom. The builder samples the height map again at each step. It precomputes a smoothstep camera path with integer arithmetic. The handheld streams the views and controls the crop, characters and input. The browser previews the same script.

## Give a shortcut a guard

Try [Ember Watch](../examples/watch.json). Start the game and go right as soon as the camera lands. The red ghost catches you. Wait until it moves off the crossing or use Select to find the long way around.

To add a ghost to a perspective game, enable **Camera moves** in the map editor. Choose **Set patrol** and pick two ends of a straight row or column of level grass or trail. The red dots mark the lane. Keep a safe route around it to every pickup and the exit. The guide, auto walk and recorded playtest all use those safe paths. The reported shortest route excludes patrol tiles.

In JSON, include `"cinema": {}` if you don't already have camera settings. Add `"patrol": [[7,7],[7,5]]` at the top level to send the ghost from column 7, row 7 to column 7, row 5 and back. The coordinates start at zero. Leave out `patrol` to disable it.

The ghost holds for 16 ticks and moves for 16 ticks per square. It pauses for turns, lens changes, messages and help. A hit sends you to your latest pickup or the start. You keep your items and the clock keeps ticking. You can fly across the lane but must land outside it.

The last three bytes of `TTFILM01` hold the first and last cell and signed step. Zero disables the patrol. Read-only probes C516, C517 and C518 report the ghost cell, recovery ticks and checkpoint. The controller reports them as `ghost`, `caught` and `refuge`.

## Rolling hills, light and depth

`terrain` defaults to `terraced`. Set it to `rolling` for perspective meadow, frost or ember. Heights and movement rules stay the same. In a rolling meadow, patches of grass stay fixed to the land as the camera turns. Snow keeps its pines. Snow and lava use continuous shading so you can follow the trail through a turn. The artist can still force a steep edge or cross level water with a bridge. The renderer selects one of three sprite scales and uses a checkerboard on the lower four or six rows behind scenery. That keeps the player visible without another sprite.

Set `circle` on a shot to `left` or `right` to hold the target while the camera moves. Allow at least `2 × views + 1` ticks and another 48 on later shots. The first shot can use a circle or `orbit`. Set `cinema.light` to `dawn` or `mist` to change the first 64 frames of the opening. Dawn also places a sun behind the mountains for the whole game. The orbit theme keeps its starfield. The runtime changes only the seven terrain palettes during vertical blank. Skipping restores daylight before play.

During flight the yellow pointer follows the projected pickup or exit, even when the player turns. Land on an adjacent clear square. The bright ring marks legal ground. Flight keeps the carried object visible. The Game Boy Color can show ten sprites on one scanline. In a crowded scene the courier and guide have priority over the locked gate.

Between islands the display stays on. A chapter card occupies rows 19–22 of the second background map. The runtime builds the new cover in a 320-byte scratch row beginning at DB00. It waits for the terrain transfer to finish before changing video banks.

## Link islands

Run `python3 make.py journey a.json b.json -o trip` to make a 4 MiB MBC5 ROM. Two chapters get 64 views each. Three or four get 32. All use perspective. The compiler lengthens short circles when it raises the number of views. Each chapter has 896 shot frames plus the 48-frame return.

The fixed bank holds the shared game code. Each switchable view bank contains two projections, at offsets 0 and 8192. Banks 250–253 store per-island map, sprite, music and camera records. The runtime copies one island into WRAM at C700–DAFF. The LCD stays on between islands. Bank 254 holds camera code and bank 255 holds the notice. The chapter index at C51B survives a timeout. Power off clears the session.

After testing each standalone game, the compiler replays its buttons through the joined ROM, checks the active world and arrival pixels and confirms the final restart. A second player reads the visible guide from the linked game with no map or memory access. Run `python3 make.py guide trip/game.gbc --turns 2 -o guide-check` to repeat it with a different starting angle. The browser assembles the same bytes but skips the emulator pass. Use the command line or the connector for a controller replay.

## Layout

The cartridge uses a fixed code bank and one 16 KiB switchable bank for each view. MBC5 sizes round up to a power of two. A 16, 32 or 64 view game uses 512 KiB, 1 MiB or 2 MiB respectively without `cinema`. With it, the game uses 2 MiB, 2 MiB or 4 MiB for 72, 120 or 216 projections. The penultimate bank contains the sprite loader and camera data. Its `TTFILM01` record holds zoom and flight settings, a 16-bit tick count, 225 landing flags and three bytes per tick for projection and scroll X/Y. Codes 0–7 select north-facing zoom steps. Codes 8 and above select sky bearings starting at north. The final bank holds the license.

| Offset in a view bank | Bytes | Data |
| --- | ---: | --- |
| 0 | 3,840 | Two-bit tile patterns |
| 3,840 | 896 | Tile IDs |
| 4,736 | 896 | Palette, flip and VRAM bank attributes |
| 5,632 | 450 | Foot positions for 225 map squares |
| 6,082 | 64 | Color data |
| 6,146 | 225 | Sprite size and foreground stipple by cell |
| 6,371 | 897 | Optional 0x71 marker followed by 16 sets of 28 packed colours |

The fixed bank's `TTABLE03` record stores six routes of 57 bytes each starting at offset 263. Each byte holds four two-bit directions, lowest bits first. Byte 605 holds the time limit, with zero for untimed play. The story starts at 606. The clock uses three sprites in slots 10 through 12 on classic cartridges and 12 through 14 on camera cartridges, leaving the background tile budget unchanged.

## Crossing at two heights

Try [Double Back](../examples/overpass.json). A tile in the height table with a value of 8 or more represents a crossing. Subtract 8 and divide by two for the crossing index. The low bit selects the upper road's axis (0 for X and 1 for Z). Route slots 225–227 address the three possible upper roads. The original squares address the lower roads. Ground and deck can be connected only by a path outside the crossing.

The outer border is water. The first six bytes of the actor table use that space for three deck foot positions and three sprite bases. Probe C51D is zero on the ground or the one-based upper road index. Camera games draw the keeper in a smaller pose through the arch. Classic games use stippling.

## Ending pictures

[Harbor Bell](../examples/harbor.json) uses a sandbar and an ABA signal. Its ending fills the 160 × 112 pixels above the message. [Make your own with a PNG](diorama.md). The importer allocates up to seven palettes of four colors, preserves the eighth for text and rejects more than 240 distinct tile patterns. Cinema flag bit 1 at offset 8 enables pictures. Bit 0 still enables zoom.

A single island reserves banks 122–124 (250–252 for 64 views). A journey packs two half-bank pictures per bank from 241 through 248, just above the biggest four-island terrain set. The last half-bank per island is free for a race prize. Each picture uses the standard terrain transfer and flips to the inactive page. The verifier checks the top 112 LCD rows against the indexed source pixels.

In a linked game, press Left or Right at the title to change islands. Optional race seconds occupy byte 1023 of the island metadata, outside the normal settings record. Byte 1022 identifies the final picture to swap when the player finishes a race that started on island one. C51E is nonzero during a race. The game uses no battery-backed memory.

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

The `TTABLE03` record uses 606 bytes for settings and routes. The next 385 hold the space flag, a six-byte terminated compass or tap code, and nine 42-byte text pages. Each page has two terminated strings of up to 20 characters. Page zero is the opening, pages 1–5 are pickup messages and 6–8 are ending pages. Omitting the story keeps the default instructions. Old JSON maps still build.

The Orbit theme uses the second sprite bank for the capsule and pulse. Every ROM plays a looping score from the title through gameplay. Pulse 1 handles action cues. Pulse 2 plays the island or Orbit melody and occasional chimes. The wave channel plays triangle bass and the noise channel adds percussion. The sequencer advances every 12 VBlanks, including during camera moves. The browser shows a simulation. Use the ROM to hear the music and see the final camera movement.

The read-only emulator probes at C50D and C50E report the active story page and one-based receiver position. Zero means inactive. The controller tests advance the game through its normal buttons. A verified build includes test/checkpoints.json and test/buttons.json. Story games also include test/story.png with spoilers.

For a longer check of a new build, run `python tests/restart_soak.py orbit repeated --cycles 100`. The folder named orbit needs a verified ROM. `python tests/transmission_matrix.py cases --count 360` generates games across two projections, three view counts, three quest rules, five pickup counts and four ending lengths. Pass `--probe` with an mGBA probe for a second replay. See tests/MGBA.md.

## Can someone follow the directions on screen?

Try `turntable guide orbit/game.gbc --turns 1 -o reader`. The reader identifies letters on the bottom rows of the emulated LCD using the kit’s font. It presses Start, turns right once, follows Select directions and reads the receiver prompts. The ROM is the only game file it needs. The reader never asks for the route, player position or camera angle.

Open `reader/guide.json` for the inputs and text. The last screen is `end.png` on success or `stuck.png` if the reader loses the trail. A run stops after 1,600 inputs. Use `python tests/read_lcd.py readings orbit/game.gbc` for all four starting directions. This checks the guide on a Turntable cartridge. A human still needs to judge whether the hints are easy to find and the puzzles are fun.
