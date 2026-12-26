---
name: turntable
description: Build, remix, inspect and playtest original rotating island games for Game Boy Color and ModRetro Chromatic with Turntable. Use for Turntable maps, terrain art, scripted flyovers, perspective zoom, glider flight, ROM exports and camera comparisons. Ordinary GB Studio projects and hardware flashing use their own tools.
---

# Turntable

For a connected quest, low flight, first-person dungeon, rotating island campaign, boat race, stealth puzzle, miniature golf, ring flight, turn-based battle or sliding crates, follow [the Horizon skill](../../horizon/SKILL.md) in a full checkout or open the standalone Horizon kit. Run its commands from the folder with start.py. See FIELD-KIT.md for editable games and playable replays. Local MCP tools are optional. Use the pitch command to pick a template, adapt the project, verify the ROM and review a recording. For a second version, make a blind comparison. Share only the judge folder and keep key.json private. If this download lacks Horizon, use the separate Horizon kit for those games. For any new game, design an original musical theme and distinct feedback for success and danger. Respect mute settings. Listen to the cartridge mix and report which sounds you checked.

Turn the player's premise into a game with one clear objective. Preserve user edits and make a new output folder for each build. Never flash hardware, post a file publicly or replace an existing save just to verify a game.

## Make an Adventure

Choose Adventure for keepers, crates, lifts, battles or chapter saves. With the Turntable connector, read the tool description and call `build_adventure` with 2–5 maps in `worlds` and one matching entry per map in `quests`. Use gather and keys. An empty quest gives the player a quiet stop. For the other keeper choice, test with `gift="heart"`.

In a folder containing make.py, run `python3 make.py demo castle` for puzzles or `python3 make.py demo salvage` for flight battles. Read `kit/docs/adventure.md` in the AI kit or `docs/adventure.md` in the source checkout. Copy the resulting `adventure.json` to a new name like `story.json` before editing. Run `python3 make.py story.json` to build and playtest the remix in a fresh folder. For the other gift use `python3 make.py adventure story.json --verify --gift heart -o extra-heart`.

Check `gameplay.won`, review `visual_checks` and inspect the matching scenes in `test/proof.png` before and after each change. Fix any confusing spots and rerun. Show the images, goal and first move. Link `game.gbc`, `adventure.json` and the proof. If the player wants to keep their area and gift between sessions, add `--resume` to the printed play command each time. Otherwise play starts fresh. Back up saves before switching ROMs.

For faster turns at full zoom out, try `"fastSky": true` in a quest. Busy scenes can fall back to normal turns. For a three-area 2 MiB build, run `python3 make.py compact "Games/STAR SALVAGE 01" -o smaller` with the verified build folder. If packing succeeds, inspect the smaller build's proof. Otherwise keep the original game or try again with fewer fastSky areas.

## Make an island

For a new adventure, give the player a goal they can understand on the cartridge. Build an original map, use perspective and sculpt several heights. Keep the starting path, pickups and landings clear of tall scenery. A color swap on a flat map rarely feels like a new place. Orbit gives you a starfield, planets, radio dishes, crystal spires and habitats. Pair it with the astronaut hero and start with empty color overrides.

For narrative games use the in-ROM `story` field. Write the reveal in `story.ending` so a person playing the cartridge can read it. A page consists of exactly two strings. Each line allows 1–20 uppercase letters, spaces or digits 1–5. Drop punctuation and trim spaces. Use this structure with your own text.

```json
{"story":{"intro":["MISSING AT SEA","FOLLOW THE BELLS"],"signals":[["THE BUOY IS WARM","SOMEONE WAS HERE"]],"ending":[["ONE BELL ANSWERS","FROM BELOW"]]}}
```

Intro is one page. Signals is a list of up to one page for each pickup, in collection order. Ending is a list of up to three pages. All three fields are optional. Press A to read on. Give each signal a purpose. Use a different sight or clue at each stop.

For a rotation puzzle, design crossings that matter along the route (see Rotation puzzles). An optional `frequency` string like `"WSEN"` makes the gate a receiver. Use one to five letters from NESW. Turn with B and Left or Right, then press A to lock each letter. The last lock triggers the ending. The controller test verifies the code and the story. Inspect the extra story image returned by build_rom.

## Walk over a trail and back under it

On a perspective map with terraced terrain, add `"crossings":[{"x":7,"z":7,"axis":"x"}]` beside `"title"`. Put an `=` at height 0 in column 7, row 7. The deck runs east–west at height 2. Set the tiles just east and west to walkable ground at height 2 or 3. The trail underneath runs north–south, with walkable approaches at height 0 or 1. Use `"axis":"z"` to swap directions.

You can place up to three crossings at coordinates 2–12. Leave a tile between them and keep patrols off the center. The player can't switch levels, take off or land there. Try putting a pickup across the deck, then curve the path downhill and back under the deck to the exit. Walk both routes and check the guide before you cross.

With `edit_world`, send the tile and height edits together with `settings.crossings`. To remove every deck, pass `"crossings":[]` in settings and reconnect the paths in the same call.

## Direct an opening

For a risky shortcut, try `create_world(template="watch")`. Add `"patrol": [[7,7],[7,5]]` beside `"title"` on a perspective world with cinema. Place both ends on one row or column of level grass or trail. Leave a safe path around the ghost to every goal. The guide takes that detour, so try the shortcut manually too.

For a Hollow Mountain-style approach, start with `create_world(template="lighthouse")` or `turntable new island.json --example lighthouse`. Customize the geography, goal and shots. Give the first view a landmark the player can find again on foot. Use a wide orbit to establish where the shore is, then show where to go. The camera returns to the player automatically.

```json
{"camera":"perspective","cinema":{"zoom":true,"orbit":true,"flight":1,"shots":[{"x":7,"z":7,"lens":2,"frames":145},{"x":3,"z":2,"lens":1,"frames":65}]}}
```

The whole `cinema` field is optional. A shot needs integer x,z (0–14), lens (0 ground, 1 survey, 2 whole island), frames (12–240). Use up to eight shots. For an orbit, start at lens 2 and set the first duration to at least twice the view count plus one. Omit orbit for a still opening. Omit shots for no intro. Flight unlocks after the chosen pickup count. Use 0 to start unlocked or null to disable it. Pickups, bridges and gates aren't landing sites. Give each destination an empty, reachable landing and keep the walking route solvable.

Inspect `camera_proof` as well as the victory proof. Use `["start","a"]` to skip a scripted opening. Try `["b up","b down"]` from spawn. Use `"b a"` to take off and `"a"` to land. Branch from the flight checkpoint if listed. Test a denied water landing and a safe landing. Check the returned flying flag and lens. A level with flight can bypass bridges, so put the unlock after the first required bridge if it matters.

## Shape the landscape and sound

Call `create_world(seed=42,layout="crater")` for a rim above a lake or use `layout="causeways"` for four hills linked by bridges. Both unlock a glider after the first pickup. The default river layout has two crossings. Keep the resulting JSON to edit the map. The layout is a generator setting.

Try `"terrain":"rolling"` in a perspective world with raised land. Use meadow, frost or ember. For space or orthographic views, omit terrain. Distinct heights give the player more to see when turning. In flight the yellow pointer follows the next item or gate. Land beside it and walk the last step. A dark glider shadow means keep flying. A bright ring marks a safe landing. Try landing at the edge of the island.

For a low orbit around a tower, try this camera. A circle takes at least twice the number of views plus one frame. Allow another 48 frames for a later shot to approach the target. Use either a first-shot circle or the whole-island orbit. For sunrise or clearing mist, add `"light":"dawn"` or `"light":"mist"` inside cinema with at least one shot.

```json
{"camera":"perspective","cinema":{"light":"dawn","shots":[{"x":7,"z":7,"lens":1,"frames":146,"circle":"right"}]}}
```

Pick a tune to fit the pace. Set `music` to `coast`, `dusk`, `chase`, `lighthouse`, `orbit` or `off` for effects only. For an original eight-step phrase use `"music":{"backing":"dusk","notes":["G4","B4","D5","-","E5","D5","B4","-"]}`. Use 8, 16, 32 or 64 steps. Listen to the cartridge and leave room for pickup sounds.

## Try a rotating puzzle

Run `python3 make.py diorama` from a kit folder with make.py. The overpass and harbor templates also work through the connector. On Double Back, check both under- and over- screenshots. A crossing has two independent routes. On Harbor Bell, turn off the default bearing to reveal the sandbar. Keep a dry landing between turns.

See docs/diorama.md for a complete example. The exit frequency can be one to five A/B taps (short and long), or compass letters. Never mix them. For an illustrated ending, use `python3 make.py postcards island.json shot.png -o illustrated.json` with one 160 × 112 PNG per ending page. Inspect the cartridge's actual story.png. Keep art original or supplied by the player.

For a second mode, add `--race 18 20` after the journey output path for two untimed maps. Supply one limit per island. An optional `--prize extra.png` replaces the last picture when the player races from the first island. Check that the timer allows a missed turn. The automatic story test doesn't check race difficulty.

## Make a journey

For a longer request, give each island a different decision. Teach one move on the first map, make it a shortcut on the next, then add a time limit or a patrol. Keep art consistent and write a final line that sets up the next destination.

Use two to four separate map files. The engine uses perspective and 64 views per island for two maps, 32 for three or four. Keep the shots on each island within 896 frames in total, including any extra time needed by a circle at the new view count. The return to the player is automatic. A timeout restarts that island. Start after the last win loops to the first. There is no battery save.

With the connector, call `build_journey(worlds=[...])` with complete world objects in order. It returns the linked ROM, replay GIF, report and island pictures. Check every arrival and the final wrap. Use build_rom for interactive checkpoint testing of one island. On the command line use `turntable journey one.json two.json -o trip`.

## Choose one route

- With the Turntable MCP connector, call `describe_kit`, then `create_world`. Submit whole marker moves together in `edit_world`. Use `check_world`, `preview_world` and `build_rom` with verification on. Use `press_buttons` on the build id with actions `["start","b right"]`. Pass the returned play id as from_id to branch from that spot. Inspect the returned screens and test a premise-specific constraint. Keep the returned paths. Compare two runs by id with `compare_builds`.
- With the toolkit installed, use `turntable`. From a source checkout with dependencies installed, `python -m turntable` works too. The command is provided by this kit. Never assume a similarly named public package is the same software. If necessary, install the local wheel or checkout into an isolated Python 3.11+ environment.
- With just a chat interface, return a single valid JSON object. Have the player open Turntable.html, select Map editor, import the JSON, choose Build & preview and download the ROM. Only call the game tested if you actually ran it.

Run `turntable doctor` first when using the CLI. If it says `ready: true`, skip setup. The wheel includes the linked runtime. Only use `turntable setup` if you need C source and the user agrees to a compiler download. For source builds use `turntable build island.json -o native --source --verify`.

## Build and improve one island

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

If the user wants a clip and the Turntable CLI and FFmpeg are available, run `turntable movie build -o demo.mp4`. Show the action they asked for. If an automated walk misses a flight or shortcut, play that route with `pad` and add `--buttons Flight/buttons.json` with the path to your recording. For a shorter edit, repeat `--cut FIRST LAST` in frame order. Count from boot, start at 121 or later and keep the inclusive ranges within 896 frames total. Inspect the result before sharing.

## Map contract

- Use one object with `title` (1–16 trimmed uppercase ASCII letters, digits and spaces) and `map` (15 strings of exactly 15 characters). Coordinates start at the top left. X goes right, Z goes down, both 0–14.
- Leave a one-cell `~` water border. Use `.` ground, `=` path, `+` bridge, `^` pine, `#` rock, `T` tower and `H` house. Place one `@` start, one `>` gate and one to five `*` pickups. Walkable symbols are `.=+@*>`. Movement is cardinal. The player must reach every pickup and gate.
- Optional `heights` is 15 strings of 15 digits, 0–3. Water and bridges need 0. Neighbors differ by at most one to allow movement. Omit for flat ground.
- `theme` is meadow, frost, ember or orbit. `hero` is scout, mage, bot or astronaut. `item` is gem, star or key. `views` is 16, 32 or 64. More views make turns smoother and longer. `auto_walk` is a boolean. Optional `colors` maps grass, water, path, roof, tree or rock to #RRGGBB strings.
- `rule` is gather (collect everything, then go to the gate), sequence (only the next item is active, top to bottom then left to right), or ferry (return each pickup to the gate before taking another).
- The ROM uses precomputed, height-aware scenery and live sprites. The Adventure format adds guard combat, flight battles and chapter saves. The single-island format includes glider flight. Both use baked scenery.

## Controls

Start begins or opens help. The D-pad walks. Hold B + Left or Right to rotate, then release to finish a quarter turn. Select toggles directions. When enabled, hold A to follow a route. Release A at a stop, then hold it again for the next leg.

## Rotation puzzles

For a crossing that appears after one right turn, place a + and set `"bridges":[{"x":4,"z":5,"bearing":1}]`, using its actual zero-based column and row. Bearings 0–3 count clockwise quarter turns. Put land between rotating crossings. Test both directions and make sure there's a clear place to stand before each turn. Verify with the built ROM. The walking route uses map coordinates and the controller recording includes the turns.

## Test a specific moment

Look at `test.checkpoints` in the build result. Call `press_buttons` with the build id, `checkpoint="bridge-1"` and `actions=[]` to inspect the first approach. Use the returned play id as `from_id` for alternative moves. For a radio puzzle, try a wrong lock at `receiver` and check that the letter stays put. Omit `checkpoint` when passing `from_id`. Every branch replays recorded button presses on the actual ROM. You can share `test/proof.png` with the player. Flag the ending spoilers in `test/story.png`.

Check what a player actually sees. Call `test_rom` with the build id and `guide_turns=1` or run `turntable guide build/game.gbc --turns 1 -o reader`. This second playthrough uses the visible guide after turning the camera. If it stalls, inspect `stuck.png` and `guide.json`. A pass proves the directions can be followed. Judge the terrain and puzzle clarity separately.

## Get an independent judgment

Set a round limit before editing. Keep the incumbent and change one thing. Call `blind_round` with two world objects (`first`, `second`) and a neutral `focus` question. It rebuilds both and replays controller inputs. The default limit is 300 seconds for the pair and 36,000 frames per tape.

Give only the returned packet contents to a person or separate AI judge. Keep names out of game text. The parent folder holds the mapping in plain text. The image shows spawn and first pickup. Two silent GIFs show the route. Ask for a score from 1 to 5 per side and one visible reason. Without an independent judge, leave the vote open. No model runs automatically.

Call `vote_round` once with `round_id`, scores `a` and `b`, `reason` and `judge` set to `human` or `ai`. Check which input won. Keep the incumbent on a tie. Verify the winner with `build_rom` and `test_rom` before delivery. Use fresh builds for every round.

## Compare several versions with a league

From the folder containing make.py, use verified island or Adventure build folders. Pick a fresh league folder and set limits before starting. The clock includes judging. Both button recordings count against the total frame limit, even if replay fails.

```sh
python3 make.py league new Trial "Games/CLOCKWORK CASTLE 01" --focus "Which makes the pressure plate easier to find?" --rounds 3 --seconds 900 --frames 216000 --judges 1
python3 make.py league round Trial "Games/CLOCKWORK CASTLE 02"
python3 make.py league status Trial
```

Replace the paths with the builds you're comparing. Give each independent judge only the contents of the returned `packet`. No model runs automatically. Leave the vote open until the judge has seen both GIFs and supplied scores from 1 to 5 with a visible reason. Substitute their scores and reason for this example. Use a distinct voter ID per judge and `--judge ai` for an AI reviewer.

```sh
python3 make.py league vote Trial --a 3 --b 4 --reason "I spotted the plate sooner in B" --judge human --voter tester1
```

Check `league status` for the retained ROM hash and remaining budget. Without a strict majority, the previous game stays. For another round, pass a new verified challenger to `league round`. Deliver the complete original build matching the retained hash.

## Pick a discipline for each pass

- Level design — trace the first choice from spawn. Move a landmark if the path reads like a dead end.
- Art — inspect the 160 × 144 pickup frame at native size. Separate the hero from the ground and check occlusion behind roofs.
- Camera — turn both ways at the same bridge. Check the landing and horizon. Review opening shots separately in the full build.
- Narrative — read each signal after its pickup. Make sure the clue arrives before the player needs it.
- Game feel — try a short tap, hold and reversal from the same checkpoint. Record any unwanted extra step.
- Sound — check the supplied audio in the game with permission. Mark sound untested when reviewing silent captures.
- Performance — compare turn frames and peak patterns in the build reports after the vote. Flag any skipped camera checks.
- Playtest — try the guide after a turn, a wrong input and a restart. Save the buttons that reproduce a failure.

## Verify and record a game in one session

Call `playtest_world` with the world object to build, check victory and restart, follow the guide on screen and save a GIF. Use its id or a verified build or journey id with `export_clips`. FFmpeg makes 15-second clips with the full game screen and cartridge audio. Set `layout` to `all`, `horizontal`, `square` or `portrait`. Short captures repeat. Review the PNGs decoded from each clip.

Call `deploy_check` with the same id for local ROM checks and a read-only handoff. Hardware remains untested. The plugin's `rom_inspect` must agree on path, size and SHA-256. Select the intended device and show the owner the exact target. Flashing erases existing cartridge game data. Saves may be lost and no backup is made. Protect any save the owner wants to keep. Follow the ModRetro Chromatic deployment skill for explicit confirmation and recovery. Never treat a local pass as consent to write.
