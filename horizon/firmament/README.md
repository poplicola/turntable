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

## Make a route

Run these commands in the Turntable folder.

```sh
python3 start.py flightway Blue --seed 142
python3 start.py hangar --project Blue -o Blue/Flight.html
```

Open `Blue/Flight.html`. In **Rings**, drag a ring and check the approach in the game beside it. Height changes where you’ll climb or dive. Bank changes which way the camera turns. A wider ring gives you more margin.

Pick **Watch route** to see the test pilot fly. Try the same turn at Cruise and Boost. If you miss the second ring on a hard turn, try moving it closer or holding B through the first one. **Test all routes** shows where the pilot missed. **Play cartridge** gives you the controls.

## Draw a landscape

1. Select a route and open **Landscape**. Pick Orchard, Rose gorge, Harbor or Palm coast. The rings stay where you put them.
2. Try **New seed**. Drag the width and cliff height controls, then choose a water color. The strips under the colors show the shades the game uses. The plane and gold rings keep their own colors.
3. Drag across **Draw the river**. The chart shows one repeating section from above. Each gold circle marks a ring. Use **Fit rings to river** to move every ring over the channel and aim the camera into the next bend. Their heights stay put. Fit again after changing the speed or course if you want the rings to follow it.
4. Draw the skyline. Drag across the stamp grid to paint a silhouette. Start on a painted square to erase. Set **Fly past** to **Stamps** or **Both** and choose a distance. You can also repeat the stamp along the ridge.
5. Try **Next ring** for another view. Use **Undo edit** to back up one move, including an entire brush stroke. **Auto bends** returns the river to its seeded path. **Use original** puts the route back on the standard landscape for that light. It leaves all gate edits in place.

You can draw with the keyboard too. Tab to a chart. Move left or right along the river or ridge, then use Up and Down to change it. On the stamp grid, use the arrows to move and Space to paint or erase a square.

To start with three new landscapes from the command line, add a world seed. The route seed controls the rings and score. The world seed controls the scenery.

```sh
python3 start.py flightway Cove --seed 142 --world-seed 317
python3 start.py hangar --project Cove -o Cove/Flight.html
```

## Keep your edits

Use **Save JSON** for the editable project and **Download .gbc** for the cartridge. Open the JSON in Flight School to keep working. To rebuild and record a full test, pass the saved file or a folder containing `flightway.json` to the builder.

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
| `shape` | `hills`, `canyon`, `isles` or `harbor` |
| `width`, `turn`, `relief` | Channel width 24–68, bends 0–32 and height 6–48 |
| `glints` | 0–3, from no glints to bright reflections |
| `sky`, `water`, `land`, `rock`, `tower` | Six-digit colors such as `#2176b8` |
| `path` | 16 channel positions from −32 to 32. A drawn path overrides `turn`. |
| `ridge` | 32 heights from 0 to 16 |
| `stamp` | Eight rows from 0 to 255. The high bit paints the leftmost pixel. |
| `copies` | 0–4 groups of four stamps on the horizon |
| `landmarks` | `towers`, `stamp` or `both` |
| `towers` | 0 hides passing landmarks. 1 puts them far away, 2 near and 3 close. |

## How the cartridge draws the flight

Flightway runs on Game Boy Color in double speed. Each custom landscape has 160 perspective views. The builder stores them as maps of 240 shared tiles plus 16 patterns for the trickiest edges in each view. One to three distinct landscapes fit in 512 KiB. Four to six fit in 1 MiB. Different lighting or cruising speeds can require separate copies of the same design.

During flight, the console chooses a view by distance and calculates horizontal and vertical scroll for each scanline. Climbing changes the horizon and scale. Banking shifts clouds, hills and the ground at different rates. The console projects the gates, landmarks and shadows each frame. Landmarks are scenery. Only the rings affect your score.

The source and linked runtime ship together. Editing routes needs no compiler. To check the game and compare the browser and Python builders, run the first command below. The browser comparison uses Node when available. Run the second command with GBDK-2020 if you’ve changed the C source and need to relink.

```sh
python3 -m unittest firmament.test_flightway firmament.test_world firmament.test_clipping hangar.test_landscape
python3 -m firmament.link "$GBDK_HOME" fresh.json
```

The replay checks visible pixels against the cartridge’s patterns, scroll tables and hardware sprites after boot. It also checks the ten-sprites-per-line limit. Run a handheld test before relying on timing on a physical device.


### Rebuild the shared terrain tiles

Each route uses the same 240 tiles in `firmament/terrain.2bpp`. Keeping this sheet fixed means a change to one route leaves the other routes alone. To recreate it from the original three landscapes, run these commands from the kit folder with NumPy 2.5.5 and Pillow 13.0.0. The first command needs a fresh filename. The second stays silent on a match.

```sh
python3 -m firmament.land new-terrain.2bpp
cmp new-terrain.2bpp firmament/terrain.2bpp
```
