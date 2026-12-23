# Turntable

I wanted to see what else I could make with the rotating island from [Hollow Mountain](https://jaymargalus.com/thing-a-day/hollow-mountain/). Turntable is a little kit for making Game Boy Color games. This is an early demo and I’m still working on it.

[Download the AI demo](https://github.com/poplicola/turntable/releases/download/v1.4.0-demo.1/Turntable-AI-demo.zip) and unzip it. Or grab the [full source](https://github.com/poplicola/turntable/archive/refs/heads/main.zip) if you want to draw an island in the browser.

## Start with AI

Open the unzipped folder in Codex or Claude Code. Paste this into chat and swap in your own idea.

> Read SKILL.md and use Turntable to make my game. Build it, play it, fix anything confusing and show me the gameplay and ROM. Make a lighthouse keeper who earns a glider and flies across a flooded island to bring the last fishing boat home.

Your AI needs file and terminal access, plus uv or Python 3.11+ with pip. The first build may download dependencies. If the AI has no network access, run `python3 make.py prepare` in this folder once while online. On Windows use x64 Python 3.12. Each version gets its own folder under **Games** with a playable cartridge, editable map, browser preview and gameplay GIF. You can skip the installer, plugin and MCP setup.

The optional [art settings](SKILL.md#make-the-premise-visible) let the AI draw a hero, pickup and flying sprite and write the objective on the title screen. Each cinematic build records every planned shot in `test/shots.png`.

To try it yourself, run `python3 make.py` for Beacon Isle or `python3 make.py island.json` for your own map. See [the skill](SKILL.md) for the playtest workflow. To make the compact AI starter ZIP from source, run `python3 tools/ai_kit.py out-ai` with the kit dependencies available.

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

The ROM plays music as you explore. Orbit has its own melody. Turn on sound in your emulator to hear it. The browser preview and replay GIF are silent.

## Try the examples

| Game | What you're trying to do |
| --- | --- |
| Beacon Isle | Light three beacons. The first unlocks a glider. Fly across the water and land near the next light. |
| Last Orbit | Cross the gaps, collect four signals and tune the receiver at your ship. |
| Moonfall | Cross the bridges and collect three stars in order. |
| Willow Ferry | Bring each gem to the gate before you grab the next one. |
| Northstar | Follow the stars in order. Each one reveals the next. |
| Cinder Lock | Find all the keys in any order and head to the gate. |

**Start** begins the game and opens help during play. The **D-pad** walks relative to the screen. Hold **B + Left or Right** to turn. Release to settle at the next quarter turn. **Select** toggles directions. With route following enabled, hold **A** to walk to a stop, release it and hold again for the next leg.

## Direct the camera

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

## Work with an agent

Start with [the local connector](docs/connector.md) or [the skill](skills/turntable/SKILL.md). The skill also works as a set of instructions you can paste into a coding session. It covers the map format, what to build and how to judge a revision. A [JSON schema](docs/world.schema.json) catches structural errors. Use `turntable check` for connectivity and quest rules.

## How it works

Turntable projects a height map from 16, 32 or 64 directions. The builder packs each view into Game Boy Color tiles and palettes. The cartridge streams those views as you turn. It handles walking, pickups, the camera crop and sprites live. Pick orthographic or perspective. Add a camera script in perspective mode to change the distance and tilt. Each height has its own terrain projections. The browser simulates the scene. The emulator runs the game code.

Turntable 1.4 makes one 15 × 15 island per game. The three quest rules share a runtime. There are no saves, battles or imported 3D models. The ROM targets Game Boy Color in double-speed mode and uses MBC5 without battery RAM. It won't run on an original monochrome Game Boy. See [the engine notes and test commands](docs/engine.md) to change the game code.

## Credit

[Benj Edwards' BX3D](https://bxfoundry.com/bx3d/) got me thinking about what this could look like on a handheld. I built Turntable with Codex. The original code and example artwork are [MIT licensed](LICENSE). Keep the notice with copies. The exporter embeds it in your ROM. See [credits and library terms](NOTICE.md).
