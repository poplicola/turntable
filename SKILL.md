---
name: turntable
description: Make and playtest original Game Boy Color island adventures from a natural-language idea using the local Turntable engine. Use for rotating terrain, flyovers, gliders, story, puzzles, timed races, ROMs and gameplay recordings.
---

# Turntable

For a connected quest, low flight, first-person dungeon, rotating island campaign, boat race, stealth puzzle, miniature golf, ring flight, turn-based battle or sliding crates, follow [the Horizon skill](horizon/SKILL.md) in a full checkout or open the standalone Horizon kit. Run its commands from the folder with start.py. See FIELD-KIT.md for editable games and playable replays. Local MCP tools are optional. Use the pitch command to pick a template, adapt the project, verify the ROM and review a recording. For a second version, make a blind comparison. Share only the judge folder and keep key.json private. If this download lacks Horizon, use the separate Horizon kit for those games. For any new game, design an original musical theme and distinct feedback for success and danger. Respect mute settings. Listen to the cartridge mix and report which sounds you checked.

Work in the folder containing this file and make.py. Take the player's idea through to a playable ROM. Preserve their source and earlier builds. Keep everything local unless asked to share or flash it.

Use a terminal and a file editor. Pick an available Python command. The examples use `python3`. On Windows use x64 Python 3.12 via `py -3.12`. If only uv is available, use `uv run --no-project --python 3.12 make.py`. The launcher uses existing Python dependencies, uv or an isolated local environment. The first run may need internet. If network access is blocked, tell the player to run `python3 make.py prepare` once in this folder in a connected terminal. This sets up local dependencies for offline work. Keep the folder in place afterward. No MCP server, global install, API key, compiler or Codex configuration is required.

## Choose a starting point

- For keepers, crates, combat or saves, follow **Make an Adventure** below.
- For one island with a glider, a race or a puzzle, follow **Make an island**.
- For two to four islands with separate goals and a shared replay, see **Make a journey**.
- If the player supplied a JSON file, copy it under a fresh name before editing. Run `python3 make.py "my game.json"` on the copy. It detects Adventure and island files automatically.

Read the JSON result on stdout. Use the printed `folder` path, including its number. The quick commands create new folders under Games in the working directory. For commands with `-o`, choose a fresh destination yourself. Inspect the images, fix concrete problems and rerun before handing over the game. Give the player links to the final ROM, editable source and preview. Tell them the goal, first move and what the emulator checked. Never infer a pass from the presence of a file.

## Make an Adventure

1. Run `python3 make.py demo castle` for a five-area puzzle game or `python3 make.py demo salvage` for three flight battles. The short forms `castle` and `salvage` work too. For an original game you can start directly from the JSON in `kit/turntable/castle.json` or `kit/turntable/star-salvage.json`. In a source checkout, omit the `kit/` prefix here and in the docs paths below.
2. Copy the build's `adventure.json` or the starter file to a new name next to make.py, such as `icehouse.json`. Read `kit/docs/adventure.md`. Pair 2–5 maps in `worlds` with the same number of entries in `quests`. Use gather, keys and a perspective camera. An empty quest is fine. Change the map or the puzzle as well as the story. For the icehouse prompt, area two uses index 1. Set its theme to frost and move its plate from [8,8] to [7,8]. Check the earlier ending and new clue agree.
3. Run `python3 make.py icehouse.json`. Check `gameplay.won`, review `visual_checks` and inspect `test/proof.png`. Compare the changed scene against the original. If a prop is hidden, adjust the scenery or prop and test again. To try the other keeper gift, run `python3 make.py adventure icehouse.json --verify --gift heart -o extra-heart`. For blind testing pass two verified build folders to `python3 make.py blind` and share only the judge folder.
4. Show the matching images and link `game.gbc`, `adventure.json` and `test/proof.png`. Use the printed play command on request. Play starts fresh by default. If the player wants to keep their area and gift, add `--resume` to the play command each time. Back up saves before switching ROMs. A remix may change the save ID.

For a new theme, check the world's custom `colors` first. Remove overrides in the copy if the player wants the theme's own palette. Check `visual_checks` in the build report. Inspect the listed angles in **Turntable.html** → **Adventure** → **Import JSON** → **Preview**. Move overlapping props only if needed and replay the changed puzzle.

Optional `"fastSky": true` in a quest requests faster turns at full zoom out if the graphics fit. To try a smaller three-area ROM, run `python3 make.py compact "Games/STAR SALVAGE 01" -o smaller` with the verified build folder. Check the new proof in `smaller/test/proof.png`. If packing fails, keep the standard build or turn off fastSky in a copy and rebuild.

## Make an island

1. For an open-ended prompt, imagine three ways the player could act. Pick the one with the clearest decision the player can make on the map. Turn the player's verb into a rule. Choose one goal, a landmark you can see from the start and a payoff for reaching it. Pick a new JSON filename for this project.
2. Create a starting island. Choose the rule, theme, number of pickups and camera to fit that decision. Use `--rule ferry`, `--theme frost` or `--count 2` to vary the starter. Only add flight if it changes a route. Change the seed for a new layout. Use `--example lighthouse` instead of `--seed 24` for a camera and story reference. Use `--example last-orbit` for a space adventure. Inspect the JSON, then change the map, camera targets and story to fit the player's idea.
3. Run the JSON through make.py. It builds the cartridge, plays through it with buttons, follows the visible guide in a second run and records a GIF. Each build goes to a fresh numbered folder under Games.

```sh
python3 make.py new island.json --seed 24 --title "TIDE KEEP" --views 64 --orbit --fly-after 1 --no-auto-walk
python3 make.py island.json
```

To check the kit alone, `python3 make.py` builds Beacon Isle. Skip the demo when the user wants an original game.

## Design within the engine

Give the player a reason to steer. Set `auto_walk` to false for exploration by default. Select still shows directions. Leave assisted movement on for an accessible tour or when a player needs to solve a separate challenge. If the build warns that A alone can win, try a version with manual movement and compare. Teach the first move in the intro.

- Each map file describes a 15 by 15 island. The top left is x=0, z=0. X increases right, Z down. Keep a border of water. The map and heights each contain 15 strings of 15 characters.
- Use `~` for water, `.` for ground, `=` for paths, `+` for bridges, `^` for trees, `#` for rocks, `T` for towers and `H` for houses. Place one start `@`, one exit `>` and one to five pickups `*`. Set heights from 0 to 3. Water and bridges stay at zero. Keep all objectives connected on foot with steps of one level or less.
- Pick a rule. `gather` allows any order, `sequence` reveals one objective at a time in map order (top to bottom, left to right within a row), and `ferry` brings each item home separately. A bridge can turn into a puzzle with `{"x":4,"z":5,"bearing":1}` in `bridges` on a + tile. Bearings 0–3 count right quarter-turns. Separate these bridges with room to turn. An optional `frequency` of one to five letters from NESW adds a final compass puzzle.
- Pick meadow, ember, frost or orbit. Customize `colors` with hex values for grass, water, path, roof, tree and rock, e.g. `{"water":"#254178"}`. The heroes are scout, mage, bot and astronaut. Items are gem, star and key. Titles allow 1–16 uppercase letters, digits and spaces. Explain any requested feature the engine can't represent. For combat or chapter saves, choose Adventure.
- Add a reason to finish. A story page is exactly two lines. Each uses 1–20 uppercase letters, spaces or digits 1–5. Write one intro page, up to one signal per pickup (fires at collection, before a ferry delivery) and up to three ending pages. Show the player what changed in the world.

```json
{"story":{"intro":["THE TIDE IS RISING","FIND THE LOST LIGHT"],"signals":[["THE GLIDER IS YOURS","B AND A TO FLY"]],"ending":[["THE LIGHT RETURNS","A SHIP ANSWERS"]]}}
```

## Walk over a trail and back under it

On a perspective map with terraced terrain, add `"crossings":[{"x":7,"z":7,"axis":"x"}]` beside `"title"`. Put an `=` at height 0 in column 7, row 7. The deck runs east–west at height 2. Set the tiles just east and west to walkable ground at height 2 or 3. The trail underneath runs north–south, with walkable approaches at height 0 or 1. Use `"axis":"z"` to swap directions.

You can place up to three crossings at coordinates 2–12. Leave a tile between them and keep patrols off the center. The player can't switch levels, take off or land there. Try putting a pickup across the deck, then curve the path downhill and back under the deck to the exit. Walk both routes and check the guide before you cross.

## Guard a shortcut

Try `"patrol": [[7,7],[7,5]]` beside `"title"` for a red ghost like the one in Ember Watch. Use a perspective map with `cinema` and choose two endpoints on one row or column. Every square between them, including both ends, must be reachable grass or trail at the same height. Leave a safe detour to every goal. A hit sends the hero to the last pickup with all items intact. You can fly over the lane and land beyond it. The guide and automatic test take the safe route, so try the shortcut yourself with the controller and check that timing makes a difference.

## Race the clock

For a rescue, escape or delivery run, try `--seconds 45 --no-auto-walk` when creating the island. In JSON, put `"seconds": 45` beside `"title"`. Use a whole number from 1 to 255. Omit the field for untimed play.

Give the player a route choice, like an early detour to unlock a shortcut by air. Start with a generous limit. The clock runs while walking, standing still, turning, zooming or flying. It pauses for the opening, help, pickup messages and the final radio puzzle. The last five seconds turn red and beep. At zero, press Start to return to the title.

Both tests must beat the clock on foot. Compare the recorded route with the guide before tightening the limit. Leave time for a person to find their bearings. The guide can take a longer route. Short trials skip optional camera exercises and say so in `test/results.json`. To test a 10-second deadline, run `python3 make.py pad "Games/TIDE KEEP 01" '[{"frames":660}]' --checkpoint spawn -o timeout-check` on a build with that limit. Look for `timeout` and zero seconds left.

## Make the premise visible

Use the player's idea to choose the rule, route, colors and opening. Draw the character and pickups when stock icons would confuse the player. Keep the objective specific. Use an optional `art` object. Its `goal` replaces the title's default objective. Match the count and name what the player does. Use the story line limits above.

```json
{"art":{"goal":"LIGHT 3 BEACONS","item":["..oooo..",".o....o.","oooooooo",".ox++xo.",".o++++o.",".ox++xo.","oooooooo","..oooo.."]}}
```

Draw `item` as 8 strings of 8 pixels. Draw `hero` and, if flight is enabled, `wing` as 16 strings of 16 pixels each. Use dots for transparency, o for ink, + for cream and x for accent. Face right, feet centered at the bottom. The hero setting controls accent (scout red, mage purple, bot cyan, astronaut orange). Items use gold and wings orange. Check that the silhouette survives the trip to the far side of the island.

## Direct the camera

Use perspective and a few distinct heights. Pick an opening that suits the game. Show the rescue destination first, sweep along the clues or orbit a summit. The camera returns to the player automatically. Aim the second shot at a landmark. Use up to eight shots, each 12–240 ticks at about 60 ticks a second. Lens 0 is close, 1 is survey and 2 is the whole island. An opening orbit requires lens 2 first and at least twice the view count plus one tick. Flight unlocks after the specified number of pickups. Zero enables it immediately. Null disables it. Leave open ground near the landing.

```json
{"camera":"perspective","cinema":{"orbit":true,"zoom":true,"flight":1,"shots":[{"x":7,"z":7,"lens":2,"frames":145},{"x":4,"z":3,"lens":1,"frames":70}]}}
```

## Shape the landscape and sound

With a seed, add `--layout crater` for a rim above a lake, or `--layout causeways` for four hills linked by bridges. Both unlock a glider after the first pickup. The default river layout has two crossings. Keep the resulting JSON to edit the map. The layout is a generator setting.

Try `"terrain":"rolling"` in a perspective world with raised land. Use meadow, frost or ember. For space or orthographic views, omit terrain. Distinct heights give the player more to see when turning. In flight the yellow pointer follows the next item or gate. Land beside it and walk the last step. A dark glider shadow means keep flying. A bright ring marks a safe landing. Try landing at the edge of the island.

For a low orbit around a tower, try this camera. A circle takes at least twice the number of views plus one frame. Allow another 48 frames for a later shot to approach the target. Use either a first-shot circle or the whole-island orbit. For sunrise or clearing mist, add `"light":"dawn"` or `"light":"mist"` inside cinema with at least one shot.

```json
{"camera":"perspective","cinema":{"light":"dawn","shots":[{"x":7,"z":7,"lens":1,"frames":146,"circle":"right"}]}}
```

Pick a tune to fit the pace. Set `music` to `coast`, `dusk`, `chase`, `lighthouse`, `orbit` or `off` for effects only. For an original eight-step phrase use `"music":{"backing":"dusk","notes":["G4","B4","D5","-","E5","D5","B4","-"]}`. Use 8, 16, 32 or 64 steps. Listen to the cartridge and leave room for pickup sounds.

## Try a rotating puzzle

Run `python3 make.py diorama` from a kit folder with make.py. The overpass and harbor templates also work through the connector. On Double Back, check both under- and over- screenshots. A crossing has two independent routes. On Harbor Bell, turn off the default bearing to reveal the sandbar. Keep a dry landing between turns.

See kit/docs/diorama.md for a complete example. The exit frequency can be one to five A/B taps (short and long), or compass letters. Never mix them. For an illustrated ending, use `python3 make.py postcards island.json shot.png -o illustrated.json` with one 160 × 112 PNG per ending page. Inspect the cartridge's actual story.png. Keep art original or supplied by the player.

For a second mode, add `--race 18 20` after the journey output path for two untimed maps. Supply one limit per island. An optional `--prize extra.png` replaces the last picture when the player races from the first island. Check that the timer allows a missed turn. The automatic story test doesn't check race difficulty.

## Make a journey

For a longer request, give each island a different decision. Teach one move on the first map, make it a shortcut on the next, then add a time limit or a patrol. Keep art consistent and write a final line that sets up the next destination.

Use two to four separate map files. The engine uses perspective and 64 views per island for two maps, 32 for three or four. Keep the shots on each island within 896 frames in total, including any extra time needed by a circle at the new view count. The return to the player is automatic. A timeout restarts that island. Start after the last win loops to the first. There is no battery save.

Run each map through the single-island workflow first. Then use a fresh destination.

```sh
python3 make.py journey harbor.json ridge.json bakery.json -o Games/Trip-01
```

Deliver the top-level game.gbc and playthrough.gif. Inspect report.json and test/spawn-*.png for the combined game. Each island-N subfolder has its editable world.json, inspector.html, solo ROM and controller checkpoints. Run pad on a single island folder. To try the bundled example, run `python3 make.py journey`. The example sources are in kit/examples/duck-1.json through duck-3.json in the AI kit and examples/ in the source tree.

## Play, judge and revise one island

Read the printed result and look at the actual images in the named folder. Check test/proof.png, test/camera.png and test/story.png when present. Inspect test/shots.png for each opening shot in order. The guide points at the first remaining pickup in map order. Compare guide_target and replay_pickups (x, z) before placing landmarks. The shortest recording may take a different route. Check whether the first objective and landing spots stand out. Look for bridges hidden behind towers and make sure you can read the ending. If image viewing is unavailable, say which checks ran.

Use the printed checkpoints to test a moment specific to this game. For example, replace the path with the folder printed by the build. Read recent.png and states.json from the new output. Hold B and tap Left or Right to turn, Up or Down to zoom. Holding A alone follows the guide when enabled. To fly, hold B first, then tap A. At a pickup checkpoint, dismiss any signal with A first. Tap A to land over open ground. Land on connected ground, a path or the start. Bridges, pickups (even collected ones) and the exit reject landing. Every objective needs a walking route. Only use a checkpoint the run listed.

```sh
python3 make.py pad "Games/TIDE KEEP 01" '["b up","b right","a"]' --checkpoint flight -o flight-check
```

Fix any concrete problems and build again. Compare the same moment in both versions. Repeat within the user's time budget. Keep the best verified version. Fix validation errors in the source and retry. On Windows ARM without a native PyBoy wheel, use x64 Python 3.12. If the guide stalls, inspect test/guide/stuck.png and test/guide/guide.json. Never claim a pass based on a file existing.

Give the player links to game.gbc, world.json, inspector.html and playthrough.gif. Mention the goal, first move and any special controls. The HTML previews the map. The cartridge and recording run the game code. To play locally on request, run `python3 make.py play "Games/TIDE KEEP 01/game.gbc"`. Use arrows, Return for Start, Backspace for Select, A for A and S for B.

The replay GIF is silent. The full source folder includes a music editor in Turntable.html.

## Record a cartridge video

If FFmpeg is on the system path, use `python3 make.py movie Games/Trip-01 -o trip.mp4` on a verified build folder. It replays the ROM with music and effects and cuts up to 15 seconds of highlights. Use `--full` for the whole controller recording. Pick a fresh filename each time. Building the game and GIF still works without FFmpeg.

For an optional shortcut, fly it with `pad` and add `--buttons Flight/buttons.json` to the movie command. Replace Flight with your pad output folder. This records the first 15 seconds after boot, even if you stop mid-flight. To pick the shots yourself, add `--cut 181 476 --cut 601 840` using frames from the recording. Count frames from 1 including boot. Start at 121 or later. Both endpoints count. Keep the ranges in order and within 896 frames total. Only use `--full` without cuts.

## Run a blind playtest

Use `python3 make.py setup --local` once if you need offline builds. If that environment breaks, `python3 make.py repair` keeps the old folder under a backup name and installs a fresh one. Both commands may need internet. Plain `setup` installs the optional GBDK compiler.

Set a stopping point before editing. One round is enough to test a single change. Edit a copy of the original. Leave names out of the question and game text.

```sh
python3 make.py blind incumbent.json challenger.json -o R1 --seconds 300 --frames 36000 --focus "Can you spot the path to the first pickup?"
```

Each round builds both islands, checks victory and restart, then replays the button tapes in PyBoy. To compare different engine versions, rebuild each with verification in its own kit and pass the two build folders instead of JSON. This replays the supplied ROMs. The time cap covers both candidates together. The frame cap applies to each replay. There's no automatic model call or spend.

Give a person or a fresh AI judge only the contents of `R1/judge`. Keep the parent folder private. It contains the mapping in plain text. Compare the start and first pickup in the PNG, then watch the silent GIFs from spawn to just before the win. Ask for scores from 1 to 5 and an observation. If nobody independent can judge, leave the round open.

Enter their scores in A, B order. Replace this example with their judgment. Use `--judge ai` for a separate AI judge.

```sh
python3 make.py vote R1 --scores 4 3 --judge human --reason "I saw the first bend in A. A tree covered it in B."
```

Read `R1/vote.json` for the reveal and ROM hashes. Keep the incumbent on ties. Recheck the winning source with the full guide test before shipping it. If you still have time and a specific issue, start a fresh round in R2. Never reuse scores after a change.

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

## Playtest, record and check a cartridge

```sh
python3 make.py playtest island.json -o trial
python3 make.py clips trial -o films
python3 make.py deploy-check trial
```

Pick fresh output folders. The first command builds the game, checks victory and restart, follows the guide from screen pixels and records a GIF. Inspect the proof and play it yourself with `python3 make.py play trial/game.gbc`.

With FFmpeg on your path, `clips` records the same 15 seconds in horizontal (1920 × 1080), square (1080 × 1080) and portrait (1080 × 1920) formats. The full LCD stays visible. Sound comes from the cartridge. Short runs repeat to fill the clip. Check `films/clips.json` for the cuts and the PNGs for decoded stills. Add `--layout portrait` to export just one format. Both `clips` and `deploy-check` also accept verified journey folders.

The last command checks the ROM header, checksums and build hash. On an island or journey it follows the visible guide. On an Adventure it plays through to the ending and checks both copies of a temporary checkpoint after restarting. It lists nearby saves without opening them. There's no hardware probe, save backup or cartridge write. A single-island ROM uses no battery RAM. An Adventure uses 8 KiB. Neither tells you what saves are on the cartridge you’re replacing.

For an approved ModRetro Chromatic handoff, use the plugin's `rom_inspect` and match the exact path, size and SHA-256. Select the intended device through fresh discovery. Show the owner the device and ROM details. Flashing erases existing cartridge game data. Saves may be lost and no backup is made. Protect any save the owner wants to keep before proceeding. Follow the plugin's consent procedure and require explicit acceptance of that risk for the target device. Check the original operation status if interrupted. Never retry an uncertain write.
