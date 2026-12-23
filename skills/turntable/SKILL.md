---
name: turntable
description: Build, remix, inspect and playtest original rotating island games for Game Boy Color and ModRetro Chromatic with Turntable. Use for Turntable maps, terrain art, scripted flyovers, perspective zoom, glider flight, ROM exports and camera comparisons. Ordinary GB Studio projects and hardware flashing use their own tools.
---

# Turntable

Turn the user's premise into a small adventure with one clear objective. Keep the world file as the editable source. Preserve user edits and make a new output folder for each build. Never flash hardware, post a file publicly or replace an existing save just to verify a game.

## Make the premise playable

For a new adventure, give the player a goal they can understand on the cartridge. Build an original map, use perspective and sculpt several heights. Keep the starting path, pickups and landings clear of tall scenery. A color swap on a flat map rarely feels like a new place. Orbit gives you a starfield, planets, radio dishes, crystal spires and habitats. Pair it with the astronaut hero and start with empty color overrides.

For narrative games use the in-ROM `story` field. Write the reveal in `story.ending` so a person playing the cartridge can read it. A page consists of exactly two strings. Each line allows 1–20 uppercase letters, spaces or digits 1–5. Drop punctuation and trim spaces. Use this structure with your own text.

```json
{"story":{"intro":["MISSING AT SEA","FOLLOW THE BELLS"],"signals":[["THE BUOY IS WARM","SOMEONE WAS HERE"]],"ending":[["ONE BELL ANSWERS","FROM BELOW"]]}}
```

Intro is one page. Signals is a list of up to one page for each pickup, in collection order. Ending is a list of up to three pages. All three fields are optional. Press A to read on. Give each signal a purpose. Use a different sight or clue at each stop.

For a rotation puzzle, design crossings that matter along the route (see Rotation puzzles). An optional `frequency` string like `"WSEN"` makes the gate a receiver. Use one to five letters from NESW. Turn with B and Left or Right, then press A to lock each letter. The last lock triggers the ending. The controller test verifies the code and the story. Inspect the extra story image returned by build_rom.

## Direct an opening

For a Hollow Mountain-style approach, start with `create_world(template="lighthouse")` or `turntable new island.json --example lighthouse`. Customize the geography, goal and shots. Give the first view a landmark the player can find again on foot. Use a wide orbit to establish where the shore is, then show where to go. The camera returns to the player automatically.

```json
{"camera":"perspective","cinema":{"zoom":true,"orbit":true,"flight":1,"shots":[{"x":7,"z":7,"lens":2,"frames":145},{"x":3,"z":2,"lens":1,"frames":65}]}}
```

The whole `cinema` field is optional. A shot needs integer x,z (0–14), lens (0 ground, 1 survey, 2 whole island), frames (12–240). Use up to eight shots. For an orbit, start at lens 2 and set the first duration to at least twice the view count plus one. Omit orbit for a still opening. Omit shots for no intro. Flight unlocks after the chosen pickup count. Use 0 to start unlocked or null to disable it. Pickups, bridges and gates aren't landing sites. Give each destination an empty, reachable landing and keep the walking route solvable.

Inspect `camera_proof` as well as the victory proof. Use `["start","a"]` to skip a scripted opening. Try `["b up","b down"]` from spawn. Use `"b a"` to take off and `"a"` to land. Branch from the flight checkpoint if listed. Test a denied water landing and a safe landing. Check the returned flying flag and lens. A level with flight can bypass bridges, so put the unlock after the first required bridge if it matters.

## Choose one route

- With the Turntable MCP connector, call `describe_kit`, then `create_world`. Submit whole marker moves together in `edit_world`. Use `check_world`, `preview_world` and `build_rom` with verification on. Use `press_buttons` on the build id with actions `["start","b right"]`. Pass the returned play id as from_id to branch from that spot. Inspect the returned screens and test a premise-specific constraint. Keep the returned paths. Compare two runs by id with `compare_builds`.
- With the toolkit installed, use `turntable`. From a source checkout with dependencies installed, `python -m turntable` works too. The command is provided by this kit. Never assume a similarly named public package is the same software. If necessary, install the local wheel or checkout into an isolated Python 3.11+ environment.
- With just a chat interface, return a single valid JSON object. Have the player open Turntable.html, select Map editor, import the JSON, choose Build & preview and download the ROM. Only call the game tested if you actually ran it.

Run `turntable doctor` first when using the CLI. If it says `ready: true`, skip setup. The wheel includes the linked runtime. Only use `turntable setup` if you need C source and the user agrees to a compiler download. For source builds use `turntable build island.json -o native --source --verify`.

## Build and improve

For a rotating island without a scripted opening, start with `moonfall`. Set `"camera":"perspective"` and sculpt the heights. Place a # on level 3 for a peak. Step down to bridges a level at a time. Check the view from the start and both ends of each crossing. Existing maps without a camera field open in orthographic mode.

Pick an appropriate example (`willow` deliveries, `north` ordered stars, `cinder` free choice) or use a seed. These commands write to fresh paths.

```sh
turntable new island.json --seed 24 --title "TIDE KEEP" --hero mage --rule sequence --views 64
turntable check island.json
turntable preview island.json -o sketch
turntable build island.json -o game-01 --verify
turntable pad game-01 '["start","b right","up"]' -o turn-test
```

Edit island.json before building. Make the shape, paths, landmarks and objective reflect the story. Use water to separate districts and bridges to join them. Place a landmark near a decision, keep trees away from narrow crossings and give the player a reason to visit both sides. Make deliberate choices about the order of pickups. Changing a title alone is not a remix.

Inspect `island.png`, `test/proof.png` and the rotations in `inspector.html`. Look for clipped towers, unclear landings, paths hidden by roofs, items that blend into the ground and walls that look walkable. Verify the direction guide and the win state on the ROM. Fix a concrete issue, run a fresh build and compare with `turntable compare game-01 game-02 -o comparison`. Lower RGB error alone doesn't prove a better game.

Deliver the winning ROM, matching world.json, inspector and evidence. Report what the player should do, what passed and where it was tested. The camera preview is a simulation. The emulator uses actual buttons, checks visible background pixels in both directions, follows a route without auto-walk, wins and restarts. This does not establish hardware compatibility.

## Map contract

- Use one object with `title` (1–16 trimmed uppercase ASCII letters, digits and spaces) and `map` (15 strings of exactly 15 characters). Coordinates start at the top left. X goes right, Z goes down, both 0–14.
- Leave a one-cell `~` water border. Use `.` ground, `=` path, `+` bridge, `^` pine, `#` rock, `T` tower and `H` house. Place one `@` start, one `>` gate and one to five `*` pickups. Walkable symbols are `.=+@*>`. Movement is cardinal. The player must reach every pickup and gate.
- Optional `heights` is 15 strings of 15 digits, 0–3. Water and bridges need 0. Neighbors differ by at most one to allow movement. Omit for flat ground.
- `theme` is meadow, frost, ember or orbit. `hero` is scout, mage, bot or astronaut. `item` is gem, star or key. `views` is 16, 32 or 64. More views make turns smoother and longer. `auto_walk` is a boolean. Optional `colors` maps grass, water, path, roof, tree or rock to #RRGGBB strings.
- `rule` is gather (collect everything, then go to the gate), sequence (only the next item is active, top to bottom then left to right), or ferry (return each pickup to the gate before taking another).
- The ROM uses precomputed, height-aware scenery and live sprites. Arbitrary meshes, combat, free flight and save files are outside the v1 world format. Don't promise them from JSON.

## Controls

Start begins or opens help. The D-pad walks. Hold B + Left or Right to rotate, then release to finish a quarter turn. Select toggles directions. When enabled, hold A to follow a route. Release A at a stop, then hold it again for the next leg.

## Rotation puzzles

For a crossing that appears after one right turn, place a + and set `"bridges":[{"x":4,"z":5,"bearing":1}]`, using its actual zero-based column and row. Bearings 0–3 count clockwise quarter turns. Put land between rotating crossings. Test both directions and make sure there's a clear place to stand before each turn. Verify with the built ROM. The walking route uses map coordinates and the controller recording includes the turns.

## Test a specific moment

Look at `test.checkpoints` in the build result. Call `press_buttons` with the build id, `checkpoint="bridge-1"` and `actions=[]` to inspect the first approach. Use the returned play id as `from_id` for alternative moves. For a radio puzzle, try a wrong lock at `receiver` and check that the letter stays put. Omit `checkpoint` when passing `from_id`. Every branch replays recorded button presses on the actual ROM. You can share `test/proof.png` with the player. Flag the ending spoilers in `test/story.png`.

Check what a player actually sees. Call `test_rom` with the build id and `guide_turns=1` or run `turntable guide build/game.gbc --turns 1 -o reader`. This second playthrough uses the visible guide after turning the camera. If it stalls, inspect `stuck.png` and `guide.json`. A pass proves the directions can be followed. Judge the terrain and puzzle clarity separately.
