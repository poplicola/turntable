# Turntable

A little game engine for **Game Boy Color** and **ModRetro Chromatic**. Make a game in your browser, use the Python tools or give [Codex a prompt](horizon/SKILL.md). You get a playable `.gbc` ROM and a project you can keep editing.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/turntable.png">
  <img src="docs/turntable.gif" width="976" alt="Three Game Boy Color games in motion. A rotating lighthouse island, a puzzle board and a speedboat race.">
</picture>

I was having fun making a little 3D-ish [Delve Deeper game](https://jaymargalus.com/thing-a-day/hollow-mountain/) and realized the tools I’d made might be useful to other people. Here’s where I’m at. It’s still a demo.

Want to play one first? [Nib the Night Thief](https://jaymargalus.com/thing-a-day/nib-the-night-thief/) is a Christmas game I made with Turntable. Walk over the bridge to steal the tree, then turn the town and sneak back underneath it.

## Play the new games

[Download the offline players](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Play.zip), unzip the folder and open **Turntable/Start.html**. You can take over a demo or download the cartridges. Try [Mothlight](horizon/panorama/README.md) to hunt for moths in the dark, learn a loop in [Sunspire](horizon/skyway/README.md), or grab a friend for [the two-player flight](horizon/skyway/linked/README.md).

[Download the Horizon kit](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Horizon.zip) to make your own. It includes the Wind Atlas campaign files for both flight builds. You can build Mothlight from this repository alone with the tools in its guide.

## Try it in your browser

Open [horizon/Water Race.html](horizon/Water%20Race.html) from a downloaded copy of this repository. Move a gate and click **Play cartridge**. Download the .gbc to keep the game and save the project to keep editing.

To build the nine examples and the Ember Wood remix, open a terminal in [horizon](horizon/) and run the command below with Python 3.12. It takes a few minutes to build the games and play through them.

    python3 start.py kit Field

For just the rotating island, run `python3 start.py example "Far Vale" -o Fox` and open **Fox/Play.html**. Choose **Watch intro** for the full camera sweep or **Watch run** to see the solution.

Open **Field/Start Here.html**. Pick a game, choose **Watch run** and press an arrow to take over. You can fly a canyon, call a moth through a maze, turn an island, race a river, play nine holes or take two different paths through a story. [Here’s how to edit them](horizon/FIELD-KIT.md).

## Make a game with AI

Open [horizon/](horizon/) in Codex or Claude Code. Give it file and terminal access and try this.

> Read SKILL.md. Make nine holes of miniature golf called Meadow Brook. Use the seed meadow. Give it an original tune, play every hole in the emulator and show me the replay. Keep the editable project and the Game Boy Color ROM.

You can also run `python3 arcade.py new golf --count 9 --seed meadow --title "Meadow Brook" -o Links` in that folder. Python 3.12 is a good starting point. The first build may download packages. You don’t need a plugin, an MCP server or a separate GBDK install.

The [Horizon guide](horizon/README.md) explains how to build a single game or editor. [Companion](horizon/COMPANION.md) is an optional MCP server for an assistant to play the game, try different inputs and look at the pictures. For the island camera, the builder draws views on your computer. The cartridge streams them as you turn and the handheld runs the game.

## Turntable 1.7 and the original map editor

For Clockwork Castle, [download the full repository](https://github.com/poplicola/turntable/archive/refs/heads/main.zip). Unzip it and open **Turntable.html** in the top folder. Choose **New project** to draw a map, or choose **Adventure** → **Try Clockwork Castle**. Select Brass Foundry, click **Preview** and drag to rotate. Use **Edit map** to move a prop and check the view again. The editor runs on your computer. Save your JSON before you close it.

**Working with AI?** Open the root of the full repository in Codex or Claude Code. Check that [make.py](make.py) is in that folder, then paste this into chat.

> Read SKILL.md and run python3 make.py demo castle. Make a copy of adventure.json and turn the Brass Foundry into an icehouse. Move the pressure plate one square left. Give me a clue about where to push the crate. Play through the new game, fix anything that gets in the way and show me the puzzle before and after. Give me the game and the file I can edit.

Look under **Games** for two numbered folders. Open **test/proof.png** in each one to see what changed. Keep **adventure.json** to edit the game. To play, ask your AI to launch **game.gbc** or run the play command printed after the test. Press Enter, walk right to the clocksmith and press A. To keep your chapter and gift between games, add `--resume` to the play command each time. Leave it off for a practice run that won’t touch your [checkpoint](docs/adventure.md#saves).

The original 1.7 preview is still in the root folder. The [earlier public demo](https://github.com/poplicola/turntable/releases/download/v1.4.0-demo.1/Turntable-AI-demo.zip) is still available.

## Remix an Adventure

Run these commands from the folder containing `make.py`. Use `python3 make.py demo salvage` to try a flight battle. The short forms `python3 make.py castle` and `python3 make.py salvage` also work. Make a copy of the resulting **adventure.json** next to **make.py**, name it **my-game.json** and edit it. Run `python3 make.py my-game.json`. Turntable plays through the new version and puts it in a fresh numbered folder under **Games**. [See the Adventure rules](docs/adventure.md).

For quicker turns when you're zoomed all the way out, try **Fast sky turns** in the Adventure editor or set `"fastSky": true` in a quest. A busy scene may still turn at normal speed. To fit a three-area Adventure in 2 MiB, try **Compress tiles to 2 MiB**. From the terminal, run `python3 make.py compact "Games/STAR SALVAGE 01" -o smaller`, using the folder your build printed and a fresh output name. If the tiles don't fit, keep the 4 MiB game or try fast turns in fewer areas.

## More games

Run `python3 make.py diorama` to try two small games on one cartridge. In *Double Back* you cross a bridge twice, once on top and once underneath. In *Harbor Bell* you turn the island to bring up a sandbar. Press Select at the title to race the clock. [Here's how to make one](docs/diorama.md).

For a three-island trip, run `python3 make.py journey` and open the new folder under **Games**. In *Duck Post*, Pip has two letters to find, three candles to light and a cake delivery to make before a ghost catches up. You can watch the whole trip in **playthrough.gif**.

Choose **Try Duck Post** in the browser to start with the three example maps. To build your own trip in **Turntable.html**, save a JSON file for each island. Open **Link islands into a journey**, select **Add JSON** and put the maps in play order. Choose **Build journey**, then **Download .gbc**. A two-island game gets 64 views per island. Three or four islands get 32. Press Start after winning each chapter to reach the next. The game loops after the last one. Progress lasts until power off.

## Make your own island with AI

Open the unzipped folder in Codex or Claude Code. Paste this into chat and swap in your own idea.

> Read SKILL.md and use Turntable to make my game. Build it, play it, fix anything confusing and show me the gameplay and ROM. Make a lighthouse keeper who earns a glider and flies across a flooded island to bring the last fishing boat home.

Your AI needs file and terminal access, plus uv or Python 3.11+ with pip. The first build may download dependencies. If the AI has no network access, run `python3 make.py prepare` in this folder once while online. On Windows use x64 Python 3.12 and replace `python3` with `py -3.12`. Each single-island build with `make.py island.json` gets its own folder under **Games** with a playable cartridge, editable map, browser preview and gameplay GIF. You can skip the installer, plugin and MCP setup.

The optional [art settings](SKILL.md#make-the-premise-visible) let the AI draw a hero, pickup and flying sprite and write the objective on the title screen. Each cinematic build records every planned shot in `test/shots.png`.

To try it yourself, run `python3 make.py` for Beacon Isle or `python3 make.py island.json` for your own map. See [the skill](SKILL.md) for the playtest workflow. To make the compact AI starter ZIP from source, run `python3 tools/ai_kit.py out-ai` with the kit dependencies available.

Start with four little islands connected by bridges. After the first pickup you can fly across the water. Try `--layout crater` instead for a lake surrounded by high ground. Omit `--layout` for a river with two crossings.

```sh
python3 make.py new harbor.json --seed 42 --layout causeways --terrain rolling --orbit --light dawn
python3 make.py harbor.json
```

## Make your first game in the browser

Open **Turntable.html** from the full source folder in a desktop browser. It works offline. Press **Play opening** to circle Beacon Isle and drop down to the starting path. Try **Sky**, **Survey** and **Ground**. You can turn the island at each height. Open **Edit camera moves** to aim a shot at your own landmark.

1. Choose **Map editor**. Start with an example or a blank map. Paint a start, one to five pickups and a gate. Connect them by land or bridges.
2. Try **Height**. Raise one end of a path to level 1, then add a level 2 hill. The player can climb one level per step.
3. Choose **Save JSON**. That's your editable project. Save it before you close the tab.
4. Click **Build & preview**. Turn the island and check the path from each side. The 160 × 144 view simulates the handheld crop.
5. Click **Download ROM**. Play the .gbc file in a Game Boy Color emulator or on compatible hardware.

For a chat-only workflow, choose **Copy AI prompt** in the map editor. Paste it into a chat, add your idea and bring the answer back with **Paste JSON**. By default the prompt contains instructions only. For a remix, check **Include this map in the next prompt** before copying. The editor doesn't contact an AI service. If you get an error, give the message back to the model along with the JSON.

> Make a clockwork archipelago. A little robot collects three keys in order. Make the bridges look like the hands of a watch and put the gate on a hill.

The bonus game **The Brass Hours** came from a version of that prompt. Open [the original chat output](docs/clockwork.json) with **Import JSON**. The editor reports one isolated ground tile behind the tower. You can still get every key. Try moving the tower one tile to the right and painting grass where it stood. Watch the warning disappear.

The ROM plays music as you explore. Orbit has its own melody. Turn on sound in your emulator to hear it. Use the [song editor](docs/music.md) to hear and change the tune. Replay GIFs are silent.

## Try the examples

| Game | What you're trying to do |
| --- | --- |
| Beacon Isle | Light three beacons. The first gives you a glider. Fly across the water and land near the next light. |
| [Ember Watch](examples/watch.json) | Wait for the red ghost to pass or take the longer route to the key. Fly home with both keys. |
| Last Orbit | Cross the gaps, collect four signals and tune the receiver at your ship. |
| Moonfall | Cross the bridges and collect three stars in order. |
| Willow Ferry | Bring each gem to the gate before you grab the next one. |
| Northstar | Follow the stars in order. Each one reveals the next. |
| Cinder Lock | Find all the keys in any order and head to the gate. |

**Start** begins the game and opens help during play. The **D-pad** walks relative to the screen. Hold **B + Left or Right** to turn. Release to settle at the next quarter turn. **Select** toggles directions. With route following enabled, hold **A** to walk to a stop, release it and hold again for the next leg.

## Direct the camera

Try **Rolling** with a perspective map. Aim a shot at a tall landmark, choose a direction under **Circle target** and use **Sunrise** or **Mist clearing** for the opening. The first second changes the landscape colours while keeping the text legible. In flight a pale ring means you can land here. A dark shadow means keep looking.

Start with [Beacon Isle](examples/lighthouse.json). Under **Edit camera moves**, choose a lens, aim at the map and scrub through the opening. Sky shows the whole island. Ground and Survey let you frame a specific place. The last move always brings the player home. **Build & preview** puts your changes into the downloadable game.

On the cartridge, press Start to begin. Tap A or Start again to skip the flyover. Hold B and tap Up to pull back or Down to move closer. B and Left or Right turn the island. Select shows walking directions.

In Beacon Isle, walk up twice and right four times to the first star. Press A to close the message. Hold B and tap A to take off. Fly with the D-pad. Press A to land when the bottom line says **A LAND**. Walk the last step to collect a star or finish at the gate. Flight is optional. You can finish on foot.

For a new map with a flyover, try these commands after [installing the command-line tools](docs/connector.md).

```sh
turntable new coast.json --seed 24 --orbit --fly-after 1 --shot 7 7 2 145 --shot 5 4 1 80
turntable build coast.json -o coast --verify
turntable play coast/game.gbc
```

## Put a story on the cartridge

In **Map editor**, open **Story & radio**. Try changing the opening in Last Orbit and press **Build & preview**. The same words appear on the title screen of the ROM. Each pair of lines makes a page. You have 20 characters per line. Use capital letters, spaces and the digits 1 through 5.

The opening gets one page. Pickups can each reveal a page, in the order you collect them. The ending has room for three more. Press A to read on. Leave these fields blank for a straight collection game.

Try **SWEN** as a radio code. Each pickup message shows a letter. Back at the ship, hold B and tap Left or Right to face the next heading. Press A when the letters match. The browser simulation uses Q and E to turn.

Turn **Orbit** on in the theme menu for a sky full of stars, radio dishes and a passing capsule. Choose **Astronaut** as your hero. For a crossing that only appears from one angle, Shift-click a bridge and set **Bridge visible at**. Leave a landing between these bridges so the player can turn.

## Build from a terminal

Use Python 3.11 or newer. I recommend 3.12 for a quick install. Run these commands from this README's folder in a fresh virtual environment. Installing dependencies needs an internet connection the first time.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
turntable doctor
turntable new tide.json --seed 24 --title "TIDE KEEP" --hero mage --rule sequence --views 64
turntable check tide.json
turntable build tide.json -o first --verify
turntable play first/game.gbc
```

On Windows, use `py -3.12 -m venv .venv` with Python 3.12 installed and activate with `.venv\Scripts\Activate.ps1` in PowerShell. The linked game code is included. There's no separate compiler download for a normal build.

In the desktop player use the arrows, A, S (B), Return (Start) and Backspace (Select). A build also gives you an offline **inspector.html**, the normalized **world.json**, a terrain image, a shortest route and a report. With verification on, open **test/proof.png** to see the cartridge run.

You can also verify a browser download. Click **Download ROM** and **Source JSON** after the same build. Keep the two files together and run `turntable test willow-ferry.gbc` from their folder. Use `--world FILE` if the JSON has a different name. The test checks that the ROM matches the map and this version of the editor before playing it.

Try a second version. Change the JSON or import an edited copy from the browser.

```sh
turntable preview tide.json -o sketch
turntable build tide.json -o second --verify
turntable compare first second -o side-by-side
turntable pad second '["start", "b right", "up", "start"]' -o controls
```

Use fresh output folders. Compare shows the terrain from one angle, tile use, route length and measured turn times when available. Inspect the other angles too. A shorter route can mean you accidentally put a shortcut through a mountain.

Can a player follow the on-screen directions? Run `turntable guide second/game.gbc --turns 1 -o reader`. It turns the camera once and tries to finish using only the picture and the buttons. Check `reader/guide.json` to see what it read on each step.

## Compare two versions without giving away which came first

Once you’ve played through both games, start a local league. Use your own numbered folders below. Choose a fresh name in place of Trial if you've already used it.

```sh
python3 make.py league new Trial "Games/CLOCKWORK CASTLE 01" --focus "Which makes the pressure plate easier to find?" --rounds 3 --seconds 900 --frames 216000 --judges 1
python3 make.py league round Trial "Games/CLOCKWORK CASTLE 02"
python3 make.py league status Trial
```

Give a reviewer only the contents of the printed `packet` folder. They can watch A.gif and B.gif and score each from 1 to 5. Turntable doesn't contact anyone. Record their scores and reason in place of this example.

```sh
python3 make.py league vote Trial --a 3 --b 4 --reason "I spotted the plate sooner in B" --judge human --voter tester1
```

Run `python3 make.py league status Trial` to see which game stayed in. A tie keeps the previous version. Each new round needs a new ROM. This example allows three rounds and 216,000 replay frames in all. The 15-minute clock starts at `new` and includes judging.

## Work with an agent

Start with [the local connector](docs/connector.md) or [the skill](skills/turntable/SKILL.md). The skill also works as a set of instructions you can paste into a coding session. It covers the map format, what to build and how to judge a revision. A [JSON schema](docs/world.schema.json) catches structural errors. Use `turntable check` for connectivity and quest rules.

## How it works

Turntable projects a height map from 16, 32 or 64 directions. The builder packs each view into Game Boy Color tiles and palettes. The cartridge streams those views as you turn. It handles walking, pickups, the camera crop and sprites live. Pick orthographic or perspective. Add a camera script in perspective mode to change the distance and tilt. Each height has its own terrain projections. The browser simulates the scene. The emulator runs the game code.

Each island is 15 × 15 squares. A Journey links two to four islands and keeps progress until power off. An Adventure links two to five areas and supports battles and chapter saves. The ROM targets Game Boy Color in double-speed mode and uses MBC5. Adventures use 8 KiB of battery-backed RAM. It won't run on an original monochrome Game Boy. See [the engine notes and test commands](docs/engine.md) to change the game code.


## Record a cartridge video

If FFmpeg is on the system path, use `python3 make.py movie Games/Trip-01 -o trip.mp4` on a verified build folder. It replays the ROM with music and effects and cuts up to 15 seconds of highlights. Use `--full` for the whole controller recording. Pick a fresh filename each time. Building the game and GIF still works without FFmpeg.

For an optional shortcut, fly it with `pad` and add `--buttons Flight/buttons.json` to the movie command. Replace Flight with your pad output folder. This records the first 15 seconds after boot, even if you stop mid-flight. To pick the shots yourself, add `--cut 181 476 --cut 601 840` using frames from the recording. Count frames from 1 including boot. Start at 121 or later. Both endpoints count. Keep the ranges in order and within 896 frames total. Only use `--full` without cuts.

## Credit

[Benj Edwards' BX3D](https://bxfoundry.com/bx3d/) got me thinking about what this could look like on a handheld. I built Turntable with Codex. The original code and example artwork are [MIT licensed](LICENSE). Keep the notice with copies. The exporter embeds it in your ROM. See [credits and library terms](NOTICE.md).
