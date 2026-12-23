# Turntable

Draw an island. Turn it around. Put it on a Game Boy Color cartridge.

I pulled the rotating island idea out of [Hollow Mountain](https://jaymargalus.com/thing-a-day/hollow-mountain/) and made a kit you can mess with. You can draw the map yourself, ask an AI for a map or give an agent the tools to build and play its own game.

## Make your first game

Open **Turntable.html** from the extracted download in a desktop browser. It works offline. Drag Last Orbit around and watch the radio dishes as they get closer. To see how much the camera does, switch to Orthographic in Map editor and click **Build & preview**. Older maps open in Orthographic. You can switch them to Perspective here too.

1. Choose **Map editor**. Start with an example or a blank map. Paint a start, one to five pickups and a gate. Connect them by land or bridges.
2. Try **Height**. Raise one end of a path to level 1, then add a level 2 hill. The player can climb one level per step.
3. Choose **Save JSON**. That's your editable project. Save it before you close the tab.
4. Click **Build & preview**. Turn the island and check the path from each side. The 160 × 144 view simulates the handheld crop.
5. Click **Download ROM**. Play the .gbc file in a Game Boy Color emulator or on compatible hardware.

For a chat-only workflow, choose **Copy AI prompt** in the map editor. Paste it into a chat, add your idea and bring the answer back with **Paste JSON**. By default the prompt contains instructions only. For a remix, check **Include this map in the next prompt** before copying. The editor doesn't contact an AI service. If you get an error, give the message back to the model along with the JSON.

> Make a clockwork archipelago. A little robot collects three keys in order. Make the bridges look like the hands of a watch and put the gate on a hill.

The bonus game **The Brass Hours** came from a version of that prompt. Open [the original chat output](docs/clockwork.json) with **Import JSON**. The editor reports one isolated ground tile behind the tower. You can still get every key. Try moving the tower one tile to the right and painting grass where it stood. Watch the warning disappear.

## Try the examples

| Game | What you're trying to do |
| --- | --- |
| Last Orbit | Cross the gaps, collect four signals and tune the receiver at your ship. |
| Moonfall | Cross the bridges and collect three stars in order. |
| Willow Ferry | Bring each gem to the gate before you grab the next one. |
| Northstar | Follow the stars in order. Each one reveals the next. |
| Cinder Lock | Find all the keys in any order and head to the gate. |

**Start** begins the game and opens help during play. The **D-pad** walks relative to the screen. Hold **B + Left or Right** to turn. Release to settle at the next quarter turn. **Select** toggles directions. With route following enabled, hold **A** to walk to a stop, release it and hold again for the next leg.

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

On Windows, use `py -3.12 -m venv .venv` with Python 3.12 installed and activate with `.venv\Scripts\Activate.ps1` in PowerShell. The release includes a wheel you can install in place of the source directory. The linked game code is included. There's no separate compiler download for a normal build.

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

Turntable projects a height map into 16, 32 or 64 views. The builder packs each view into Game Boy Color tiles and palettes. The cartridge streams those views as you turn. It handles walking, pickups, the camera crop and sprites live. The result is a rotating orthographic view with a fixed camera tilt. The browser simulates the scene. The emulator runs the game code.

V1 makes one 15 × 15 island per game. The three quest rules share a runtime. There are no saves, battles, free flight or imported 3D models. The ROM targets Game Boy Color in double-speed mode and uses MBC5 without battery RAM. It won't run on an original monochrome Game Boy. See [the engine notes and test commands](docs/engine.md) to change the game code.

## Credit

[Benj Edwards' BX3D](https://bxfoundry.com/bx3d/) got me thinking about what this could look like on a handheld. I built Turntable with Codex. The original code and example artwork are [MIT licensed](LICENSE). Keep the notice with copies. The exporter embeds it in your ROM. See [credits and library terms](NOTICE.md).
