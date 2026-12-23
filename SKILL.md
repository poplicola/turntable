---
name: turntable
description: Make and playtest original Game Boy Color island adventures from a natural-language idea using the local Turntable engine. Use for rotating terrain, flyovers, gliders, story, puzzles, timed races, ROMs and gameplay recordings.
---

# Turntable

Work in the folder containing this file and make.py. Take the player's idea through to a playable ROM. Make sensible choices about details they leave open. Preserve their source and previous builds. Keep everything local unless asked to share or flash it.

## Make the first version

Use a terminal and a file editor. Pick an available Python command. The examples use `python3`. On Windows use x64 Python 3.12 via `py`. If only uv is available, use `uv run --no-project --python 3.12 make.py`. The launcher uses existing Python dependencies, uv or an isolated local environment. The first run may need internet. If network access is blocked, tell the player to run `python3 make.py prepare` once in this folder in a connected terminal. This sets up local dependencies for offline work. Keep the folder in place afterward. No MCP server, global install, API key, compiler or Codex configuration is required.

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

- Make one 15 by 15 island. The top left is x=0, z=0. X increases right, Z down. Keep a border of water. The map and heights each contain 15 strings of 15 characters.
- Use `~` for water, `.` for ground, `=` for paths, `+` for bridges, `^` for trees, `#` for rocks, `T` for towers and `H` for houses. Place one start `@`, one exit `>` and one to five pickups `*`. Set heights from 0 to 3. Water and bridges stay at zero. Keep all objectives connected on foot with steps of one level or less.
- Pick a rule. `gather` allows any order, `sequence` reveals one objective at a time in map order (top to bottom, left to right within a row), and `ferry` brings each item home separately. A bridge can turn into a puzzle with `{"x":4,"z":5,"bearing":1}` in `bridges` on a + tile. Bearings 0–3 count right quarter-turns. Separate these bridges with room to turn. An optional `frequency` of one to five letters from NESW adds a final compass puzzle.
- Pick meadow, ember, frost or orbit. Customize `colors` with hex values for grass, water, path, roof, tree and rock, e.g. `{"water":"#254178"}`. The heroes are scout, mage, bot and astronaut. Items are gem, star and key. Titles allow 1–16 uppercase letters, digits and spaces. Explain any requested feature the engine can't represent. The engine doesn't support combat, saves or linked worlds.
- Add a reason to finish. A story page is exactly two lines. Each uses 1–20 uppercase letters, spaces or digits 1–5. Write one intro page, up to one signal per pickup (fires at collection, before a ferry delivery) and up to three ending pages. Show the player what changed in the world.

```json
{"story":{"intro":["THE TIDE IS RISING","FIND THE LOST LIGHT"],"signals":[["THE GLIDER IS YOURS","B AND A TO FLY"]],"ending":[["THE LIGHT RETURNS","A SHIP ANSWERS"]]}}
```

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

Use perspective and a few distinct heights. Pick an opening that suits the game. Show the rescue destination first, sweep along the clues or orbit a summit. The camera returns to the player automatically. Aim the second shot at a real map feature. Use up to eight shots, each 12–240 ticks at about 60 ticks a second. Lens 0 is close, 1 is survey and 2 is the whole island. An opening orbit requires lens 2 first and at least twice the view count plus one tick. Flight unlocks after the specified number of pickups. Zero enables it immediately. Null disables it. Leave open ground near the landing.

```json
{"camera":"perspective","cinema":{"orbit":true,"zoom":true,"flight":1,"shots":[{"x":7,"z":7,"lens":2,"frames":145},{"x":4,"z":3,"lens":1,"frames":70}]}}
```

## Play, judge and revise

Read the printed result and look at the actual images in the named folder. Check test/proof.png, test/camera.png and test/story.png when present. Inspect test/shots.png for each opening shot in order. The guide points at the first remaining pickup in map order. Compare guide_target and replay_pickups (x, z) before placing landmarks. The shortest recording may take a different route. Can a new player spot the first objective? Does a turn hide a bridge behind a tower? Can they tell where to land? Is the ending legible? If image viewing is unavailable, say which checks ran.

Use the printed checkpoints to test a moment specific to this game. For example, replace the path with the folder printed by the build. Read recent.png and states.json from the new output. Hold B and tap Left or Right to turn, Up or Down to zoom. Holding A alone follows the guide when enabled. To fly, hold B first, then tap A. At a pickup checkpoint, dismiss any signal with A first. Tap A to land over open ground. Land on connected ground, a path or the start. Bridges, pickups (even collected ones) and the exit reject landing. Every objective needs a walking route. Only use a checkpoint the run listed.

```sh
python3 make.py pad "Games/TIDE KEEP 01" '["b up","b right","a"]' --checkpoint flight -o flight-check
```

Fix any concrete problems and build again. Compare the same moment in both versions. Repeat within the user's time budget. Keep the best verified version. If validation fails, correct the source and retry. If native Windows ARM lacks a PyBoy wheel, use an x64 Python 3.12 installation. If the guide stalls, inspect test/guide/stuck.png and guide.json. Never claim a pass based on a file existing.

Give the player links to game.gbc, world.json, inspector.html and playthrough.gif. Mention the goal, first move and any special controls. The HTML is an editable simulation. The cartridge and recording run the game code. To play locally on request, run `python3 make.py play "Games/TIDE KEEP 01/game.gbc"`. Use arrows, Return for Start, Backspace for Select, A for A and S for B.

The ROM plays a looping tune automatically. Orbit games get a different
melody. Open game.gbc in an emulator with sound on to hear it. The GIF
and map preview are silent.
