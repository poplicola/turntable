# Flightway

Bank into the gold rings. Aim for the center to earn a bullseye. The arrow points toward your target and the cyan marker shows where you’ll head next.

Tap Left or Right on the title screen to choose a route. Press A to fly or B for help.

| Button | In flight |
| --- | --- |
| Left / Right | Bank |
| Up / Down | Climb / dive |
| A | Hold to boost |
| B | Hold to brake |
| Start | Pause or resume |
| B while paused | Return to the route list |

If the route asks for five of eight rings, the fifth catch qualifies you. **BONUS 03** means you have three gates left to build your score. Press A at the finish to advance or retry. B takes you back to the list. A check marks each route you’ve cleared. Records and checks last until you reset the game.

Each catch earns 50 points plus five times your speed. A bullseye within six units of the center adds 30. Multiply that by the number of consecutive catches, up to nine. At speed 4, your third straight catch earns 300 points if it’s a bullseye. A miss breaks the streak.

## Make a rescue mission

Try **Airlift** if you’d rather pull a pilot out of the river. There are nine pilots to bring home. By the third flight you’ll be doing it in the dark.

```sh
python3 start.py flightway Airlift --mission rescue
```

Open `Airlift/builds/run-001/Play.html` offline and pick **Play cartridge** or **Watch run**. The `.gbc` in the same folder runs the mission. Press Start to fly and follow the arrows.

- Dive toward the orange raft and hold B until you see **ON BOARD**.
- Climb to the blue H and hold A until you see **SAVED**. The check beside your button means you’re holding the right one.
- If you miss a drop, you’ll still have the pilot on board. You get three misses per route. Hold B to slow down on a sharp turn, then switch to A before you reach the H.

Follow the arrow and bottom-left direction until the HUD says **LINED UP**. A distant raft or H can look underneath the aircraft before you're aligned. Make short corrections near the target, then release the D-pad and keep the indicated action button held through **WINCHING** or **LOWERING**. Wait for **ON BOARD** or **SAVED** before switching buttons. Start altitude changes early so you have time to finish the sideways adjustment.

Try moving the first raft a little to the left. Open `Airlift/rescue.json` and change its `"raft": [0, 12]` to `"raft": [-12, 12]`. Each pair is `[horizontal position, altitude]`. Run this to play your edit in a fresh build folder.

```sh
python3 start.py flightway-build Airlift
```

You can write one to six routes with 2–14 rescues each. Use −44 to 44 for horizontal position, 10–16 for the raft’s altitude and 28–46 for the pad. The pilot has to dive to 18 or lower and climb back to 26 or higher, even on a route with a generous `radius`. Each pickup earns 50 points and each delivery earns 200. Coming within six units of the center adds 25 each time.

Use `--world-seed 612` to start with different scenery. To edit the mission in Hangar, run:

```sh
python3 start.py hangar --project Airlift -o "Rescue Hangar.html"
```

Open **Rescue Hangar.html**. Choose a pilot’s **pickup · B** or **drop-off · A** target, then edit its position. The raft stays between altitude 10 and 16; the pad stays between 28 and 46. Add or remove a pilot to change both targets together. **Undo edit** restores the pair, landscape and mission type.

**Test all routes** flies the native cartridge with the pickup and delivery buttons. It reports pilots saved and missed targets. You can also fly it yourself with **Play cartridge**. Save the editable pairs with **Save JSON**, or use **Download .gbc** for a cartridge. Reopen that JSON in Hangar or pass it to `flightway-build`.

To start directly in the editor, run `python3 start.py hangar --mission rescue -o "New Rescue.html"`. The **Mission** selector switches between **Ring race** and **Rescue pilots**. Converting a race pairs successive ring positions and constrains their altitude for pickup and delivery; undo the conversion to restore the original race. The landscape tools work in either mission. **Original** in the Score menu restores that route’s imported score; it also preserves an omitted music field when the project uses the default theme.

You can also start from a brief: `python3 start.py pitch "A rescue flight game with three routes" -o RiverCrew`. This creates `rescue.json`, a tested cartridge and a review that counts pilots. The automatic `iterate` route designer still models ring races; edit Rescue targets in Hangar instead.

## Make a route

Run these commands in the Turntable folder.

```sh
python3 start.py flightway Blue --seed 142
python3 start.py hangar --project Blue -o Blue/Flight.html
```

Open `Blue/Flight.html`. In **Rings**, drag a ring and check the approach in the game beside it. Height changes where you’ll climb or dive. Bank changes which way the camera turns. A wider ring gives you more margin.

Pick **Watch route** to see the test pilot fly. Try the same turn at Cruise and Boost. If you miss the second ring on a hard turn, try moving it closer or holding B through the first one. **Test all routes** shows where the pilot missed. **Play cartridge** gives you the controls.

## Inspect a target before changing the art

In Hangar, select a ring, pickup or drop-off, then choose **Inspect moment** beside the native screen. **Selected view** keeps the usual approach preview and uses a wider view in Landscape. **Landscape**, **Approach** and **Close target** let you compare the same moment after an edit. On a route with winch rescue enabled, **Mid-transfer** follows the test pilot to the middle of the lift. It works for pickups and drop-offs.

**Save frame PNG** saves the current native 160 × 144 emulator frame with the route, target and moment in its filename. It becomes available after the requested moment renders. Inspection and frame export leave your authored JSON and cartridge bytes unchanged. If the test pilot passes the target without reaching a lift, Hangar says so instead of presenting a later screen as the requested moment. Choose an earlier view or watch the route to diagnose it.

Check a downloaded cartridge against its saved JSON with `python3 start.py flightway-check rescue.json Download.gbc -o Export-check.json`. The receipt is written to a fresh path and records exact build identity. Add `--player Play.html` to check the offline player's embedded cartridge and bundled inputs. Add `--run Run.json` for a recording tied to that cartridge; when both are supplied, the recording must also match the player's bundled tape. `--play` runs a fresh controller-steered native replay. It does not replay the supplied tape or count as a manual or hardware test.

The checker reads embedded player data without running the browser page. Open the player offline and test its controls separately; the receipt marks player runtime as unchecked. If a supplied file changes while verification runs, save your edits and run the check again.

Compare the close raft, mid-lift passenger and delivery foundation at native size. Then use **Watch route** to judge banking, scroll and motion. A saved still cannot establish that a route is readable or that a player understands the controls. **Test all routes** checks the controller's route completion; play the cartridge yourself as a separate check.

## Draw a landscape

1. Select a route and open **Landscape**. Pick Orchard, Rose gorge, Moon harbor, Palm coast or Alpine lake. The rings stay where you put them.
2. Try **New seed**. Drag the width and cliff height controls, then choose a water color. The strips under the colors show the shades the game uses. The plane and gold rings keep their own colors.
3. Drag across **Draw the river**. The chart shows one repeating section from above. Each gold circle marks a ring. Use **Fit rings to river** to move every ring over the channel and aim the camera into the next bend. Their heights stay put. Fit again after changing the speed or course if you want the rings to follow it.
4. Draw the skyline. Drag across the stamp grid to paint a silhouette. Start on a painted square to erase. Set **Fly past** to **Stamps** or **Both** and choose a distance. You can also repeat the stamp along the ridge.
5. Try **Next ring** for another view. Use **Undo edit** to back up one move, including an entire brush stroke. **Auto bends** returns the river to its seeded path. **Use original** puts the route back on the standard landscape for that light. It leaves all gate edits in place.

**Alpine lake** adds snow-faced slopes and evergreen silhouettes. Its Land color tints the snow, while Rock tints the shaded slopes. The height control changes the snowline coverage. Existing generated routes keep their previous scenery choices. Try `examples/alpine-rescue.json` for a three-route rescue flight through the mountains.

You can draw with the keyboard too. Tab to a chart. Move left or right along the river or ridge, then use Up and Down to change it. On the stamp grid, use the arrows to move and Space to paint or erase a square.

To start with three new landscapes from the command line, add a world seed. The route seed controls the rings and score. The world seed controls the scenery.

```sh
python3 start.py flightway Cove --seed 142 --world-seed 317
python3 start.py hangar --project Cove -o Cove/Flight.html
```

## Keep your edits

Use **Save JSON** for the editable project and **Download .gbc** for the cartridge. Open the JSON in Flight School to keep working. To rebuild and record a full test, pass the saved file or a folder containing `flightway.json` or `rescue.json` to the builder. If a folder holds both, choose the exact JSON file.

```sh
python3 start.py flightway-build Blue
python3 start.py flightway-build "Downloads/BLUE (1).json"
```

Each build gets a fresh folder in `builds`. Look for the .gbc and its SHA-256, screenshots, a button replay in `inputs.json` and a soundtrack preview in `Listen.html`. PyBoy runs the cartridge for the replay. The test pilot reads the plane’s position and presses the buttons. It never changes the game’s memory. Pass `--no-play` to skip this test.

## Edit the JSON by hand

Give `title` up to 15 uppercase letters, digits and spaces. Each of the 1–6 entries in `routes` has these fields.

| Field | Value |
| --- | --- |
| `name` | Up to 14 uppercase letters, digits and spaces |
| `light` | `sun`, `ember` or `moon` |
| `need` | Rings needed to qualify, from 1 to the gate count |
| `speed` | Cruising speed from 3 to 5 |
| `radius` | Catch radius from 10 to 16 |
| `gates` | 3–28 positions in flight order |
| `music` | Optional Turntable score. Leave it out for the route’s theme. |
| `world` | Optional landscape. Leave it out for the original scenery. |

Each gate has three whole numbers. `x` runs from −44 on the left to 44 on the right. `height` runs from 10 to 46. `bend` turns the view from −16 to 16 as you approach.

A landscape needs only a seed. For example, put this object in a route’s `world` field to fly past your own island beacons.

```json
{
  "seed": 317,
  "shape": "isles",
  "water": "#147caa",
  "landmarks": "stamp",
  "stamp": [24, 60, 126, 255, 126, 60, 24, 36]
}
```

| Landscape field | Value |
| --- | --- |
| `seed` | 0–65535 |
| `shape` | `hills`, `canyon`, `isles`, `harbor` or `alpine` |
| `width`, `turn`, `relief` | Channel width 24–68, bends 0–32 and height 6–48 |
| `glints` | 0–3, from no glints to bright reflections |
| `tree_light` | 0 keeps existing shading (default). 1 lights the right-facing tree planes in Hills terrain. |
| `sky`, `water`, `land`, `rock`, `tower` | Six-digit colors such as `#2176b8` |
| `path` | 16 channel positions from −32 to 32. A drawn path overrides `turn`. |
| `ridge` | 32 heights from 0 to 16 |
| `stamp` | Eight rows from 0 to 255. The high bit paints the leftmost pixel. |
| `copies` | 0–4 groups of four stamps on the horizon |
| `landmarks` | `towers`, `stamp` or `both` |
| `towers` | 0 hides passing landmarks. 1 puts them far away, 2 near and 3 close. |
| `mist` | 0 keeps the original contrast. 1–3 draws increasing distance haze behind the near terrain. |
| `occlusion` | 0 keeps target markers clear (default). 1 lets a nearer passing landmark hide a farther marker. |
| `arcades` | 0 keeps the original banks. 1–3 adds increasing numbers of stone galleries along the river. |

### Stone galleries

In Landscape, turn **Stone galleries** up from 0 to add stone walls with arched openings along the river banks. Their roof, face and recessed opening project with the valley as you fly past. They stay beside the channel and are scenery with no collision. The setting uses the existing terrain tile budget, so it adds no hardware sprites or runtime drawing work. Try `examples/stone-reach.json` with `flightway-build` for three gallery-lined routes. Existing projects keep their original banks when this setting is absent or zero.

**Distance haze** softens the far valley into the skyline while nearby cliffs keep their material colors. The builder draws it by world depth, so a near cliff can cut into the haze. It uses the existing ridge palette and tile budget. The transition still steps at tile and terrain-segment boundaries. Existing projects keep their original colors when the setting is absent or zero.

## How the cartridge draws the flight

Flightway runs on Game Boy Color in double speed. Each custom landscape has 160 perspective views. The builder stores them as maps of 240 shared tiles plus 16 patterns for the trickiest edges in each view. One to three distinct landscapes fit in 512 KiB. Four to six fit in 1 MiB. Different lighting or cruising speeds can require separate copies of the same design.

Try **Wind Atlas** to see how depth changes with the landscape. On Clover Bank the slopes face the light and the pines cast shadows. In Rose Crossing the canyon walls rise into stone spires. On Sapphire Port watch the lights on the water. The builder projects these details into the terrain, leaving the hardware sprites free for the plane, rings and passing landmarks. It prioritizes tiles near the middle of the flight path when choosing the 16 extra patterns.

During flight, the console chooses a view by distance and calculates horizontal and vertical scroll for each scanline. Climbing changes the horizon and scale. Banking shifts clouds, hills and the ground at different rates. The console projects the gates, landmarks and shadows each frame. Landmarks are scenery. In a race, only the rings affect your score.

The source and linked runtime ship together. Editing routes needs no compiler. To check the game and compare the browser and Python builders, run the first command below. The browser comparison uses Node when available. If you change the C source, relink both versions with GBDK-2020. After checking the results, use the two new files in place of `firmament/runtime.json` and `firmament/rescue-runtime.json` respectively.

```sh
python3 -m unittest firmament.test_flightway firmament.test_world firmament.test_clipping firmament.test_rescue hangar.test_landscape hangar.test_rescue
python3 -m firmament.link "$GBDK_HOME" fresh.json
python3 -m firmament.link "$GBDK_HOME" fresh-rescue.json --rescue
```

The replay checks visible pixels against the cartridge’s patterns, scroll tables and hardware sprites after boot. It also checks the ten-sprites-per-line limit. Run a handheld test before relying on timing on a physical device.


### Rebuild the shared terrain tiles

Each route uses the same 240 tiles in `firmament/terrain.2bpp`. Keeping this sheet fixed means a change to one route leaves the other routes alone. To recreate it from the original three landscapes, run these commands from the kit folder with NumPy 2.5.5 and Pillow 13.0.0. The first command needs a fresh filename. The second stays silent on a match.

```sh
python3 -m firmament.land new-terrain.2bpp
cmp new-terrain.2bpp firmament/terrain.2bpp
```

### Winch rescue

A Rescue route can add `"hover": 48` to require a sustained hold at each target. Use 24–90 frames; omit the field or set it to 0 for the original fly-through pickup. In Hangar, enable **Winch rescue: hold position** and adjust **Hold duration**. The setting applies to the selected route, and Undo restores it.

Stay aligned as you reach the raft and hold B until the six-segment progress meter finishes. At the pad, climb and hold A. Forward movement stops during a valid hold. Drifting away or releasing the button resets progress and resumes the approach. Pause freezes the hold. A missed approach still uses one of your three tries.

The small load travels between the aircraft and target during the hold. Higher delivery pads have a small foundation projected toward the water plane. It uses spare sprite capacity after the aircraft, targets and scenery; crowded views may omit it. Existing routes keep their original rules when the option is absent. Converting to a ring race removes the winch setting; Undo brings it back.

### Waterfalls

Set a landscape's `"falls"` to 1, 2 or 3 for sparse, several or frequent waterfalls. Omit it or use 0 to keep the original cliffs. Hangar exposes the same setting as **Waterfalls** under Landscape. The falling sheets project down the banks to a splash at river level. They use the existing terrain tiles and no hardware sprites. They are scenery with no collision.

Try `python3 start.py flightway-build examples/cascade-crew.json` for three winch rescue routes with waterfalls and the existing Harbor Rescue score. Open the JSON in Hangar to change the hold durations, rescues or scenery.

### Profiling a flight

`python3 start.py bench YourGame.gbc -o NewReport` replays a standalone cartridge.
Each route in `camera.json` now includes a `profile` with full histograms and
nearest-rank median, 95th and 99th percentiles for draw completion scanline,
presentation completion scanline, loop frames and peak sprites on a line.
The same fields appear in a fresh flight build's `results.json`.

These are native telemetry samples at emulator frame boundaries, during the
controller-steered part of each flight. They exclude launch and result
transitions. `late_loops` counts increments of the cartridge's late-loop
counter during that sampled interval, including an eight-bit wrap. A late
loop can span more than one missed refresh, so this isn't a missed-frame total.
Scanline numbers are positions in the LCD frame, not elapsed CPU times. Use
matched controller runs when comparing changes. Physical hardware timing
still needs a handheld test.


For more distinct lit and shaded tree faces, set `"tree_light": 1` in a route’s `world` object, or enable **Light forest faces** under Landscape in Hangar. It affects Hills terrain only. Omit the field or use 0 to preserve existing shading. The lit face uses the landscape’s highlight color. In moonlit Hills, that highlight blends the authored land and sky colors toward white, keeping forest and cliff faces in the same palette. Sprite targets keep their original colors. Compare lit and unlit shading in Hangar when choosing a palette. The brighter faces are compiled into the ground views, so they use no extra sprites or runtime drawing. Different settings on otherwise identical Hills routes require separate terrain banks.

An authored landscape can set `smooth: 1` to fill motion gaps between stored ground views while braking. It uses vertical reprojection, so raised cliffs and waterlines can shift slightly. Missing or zero keeps the original geometry. Hangar exposes the same option as **Smooth ground motion**; it shares the terrain banks with the unsmoothed route.


### Terrain packing and repeated views

Authored landscapes prioritize the near center when assigning the 16 escape
patterns in each view. Matching reflected shapes share a slot. This improves
foreground edges at the expense of some distant detail; it keeps the original
240 shared tiles, 896-byte view format and ROM bank budget. Stock landscapes
retain their original packing.

The native renderer skips a terrain transfer when its bank and address have
not changed. Palette, horizon, object-art and HUD updates still run. The
strong-bank aircraft uses a foreshortened wing within the existing sprite atlas.


### Rescue character and titles

Airlift uses one animated helmeted passenger on close raft views and during
winch transfer. The near raft art leaves room for this same figure, so a lift
doesn't leave a second occupant behind. Two poses share the existing 116-cell
object atlas; the scene still admits at most ten sprites per scanline. The
figure overlaps the aircraft and platform at transfer endpoints.

Titles longer than ten characters wrap at a balanced word boundary when
both lines fit ten cells. A long single word falls back to a character split.
Each line is centered in pixels and outlined against the sky. Short titles
keep their slanted display lettering. This work happens at boot; long titles
take 3–4 more emulator frames to become ready than the unoutlined version.

Low-relief Alpine terrain scales its snow threshold with mountain relief,
so gentle slopes retain pale tops above shaded rock. At relief 26 and above,
the snow threshold stays at its original cap. Existing terrain shapes and
generated preset order are unchanged.

Alpine night routes tint the two snow highlights toward the authored sky color.
Dark sidewalls stay unchanged, keeping the foreground in the same night light
as the sky while leaving aircraft and rescue markers distinct.

The `examples/moon-forest.json` rescue project shows this lighting in three moonlit palettes. It is a separate six-pilot campaign; Alpine Rescue and Cascade Crew keep their existing routes.
