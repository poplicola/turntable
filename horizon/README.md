# Turntable Horizon

**Field Kit preview**

Give Codex a game idea or start with one of the examples below. You'll get an editable project and a Game Boy Color cartridge file you can open in an emulator.

## Play first

If you have the Field Kit, open **Start Here.html** and try Far Vale. Press Start to land. Hold B and tap Up to see the valley from above. Choose **Watch run**, then press an arrow to take over. Drag the timeline back to try another move.

With this source folder and Python 3.12 you can make the same kit. Run the command below in a terminal here. Leave a few minutes for the games to build and play through.

    python3 start.py kit Field

Open **Field/Start Here.html**. [The Field Kit guide](FIELD-KIT.md) covers the editors, recording a run, editing a quest and giving someone else the controls. To start with a single tool, try one of these.

| What you want to make | Run in this folder | Next step |
| --- | --- | --- |
| A landscape you can turn in your hand | `python3 start.py sculpt` | Draw a shoreline, choose a camera move and build the game. Add an island to get two guides and a story. |
| A low flight over a river | `python3 start.py hangar` | Open Flight School. Drag a ring, change a bend and try it in the cartridge. [Flightway](firmament/README.md) |
| A flight with banks, loops and dives | `python3 start.py skyway skyway/sunspire.json --preview Sunspire` | Open Sunspire/preview.png. Edit the camera and rings in the JSON file. Add `--scenery steady` to compare the coast at the same tile count. [Skyway](skyway/README.md) |
| A pilot rescue over a river | `python3 start.py hangar --mission rescue` | Edit raft and delivery-pad pairs, draw the banks and test all pilots in the cartridge. [Rescue](firmament/README.md#make-a-rescue-mission) |
| Mothlight on a 4 MiB cartridge | `python3 panorama/afterglow.py LastLight --gbdk /path/to/gbdk` | Play Night Watch or Second Watch. Earn nine wings across six stages and three trials. [Controls and puzzles](panorama/README.md) |
| A two-player flight | `python3 skyway/linked/build.py Wind-Atlas Pair --gbdk /path/to/gbdk` | Get the [campaign files and controls](skyway/linked/README.md). One player steers and the other calls the turns. |
| A free-turn Mothlight cartridge | `python3 panorama/build.py panorama/lanterns.json Halls --gbdk /path/to/gbdk` | Walk from dusk to dawn. Edit each floor and its lighting in one file. [Three rooms](panorama/README.md) |
| A lantern puzzle | `python3 start.py lantern` | Open Lantern. Draw a hall and lead a moth home. [Mothlight](DEPTHS.md) |
| A trip with two endings | `python3 start.py quest Kitefall --terrain highlands` | Open the logbook. Run `python3 start.py story Kitefall` to rewrite it. [Kitefall](QUESTS.md) |
| A new score | `python3 start.py sound` | Listen to the voices, change an instrument and compare the full mix to effects alone. [Music and sound](SOUND.md) |

## Try one example

    python3 start.py example
    python3 start.py example "Far Vale" -o Fox

The first command lists the nine games. The second builds just one. Open **Fox/Play.html** and choose **Watch intro** or **Watch run**. Edit **Fox/maps/1.json** and run `python3 start.py remix Fox -o SecondFox` to play your version. Use a fresh output folder each time.

## Start with an idea

Open this folder in Codex and tell it what you’d like to play. Try this to start.

> Read SKILL.md. Make a spooky Game Boy Color game about a lighthouse keeper who discovers an underwater city. Give me ten missions, an original tune, a secret and a reason to go back at night. Play it, look at the screens and listen to the game. Show me how to start.

Or open a terminal here and run one command.

    python3 start.py pitch "A lighthouse keeper discovers a city under the sea. Ten missions." -o Beacon

Open **Beacon/builds/run-001/Play.html** for controls. The **.gbc** file beside it is the game. Keep **Beacon/maps** to change the islands, music and story. [Try a different premise or compare two versions](PLAYTEST.md).

The command looks for a few keywords and picks a local starting game. You can also ask for seven holes of mini golf or a speedboat race.

    python3 start.py pitch "Seven holes of mini golf" --title "Stellar Putt" --seed spring -o Spring
    python3 start.py pitch "A three-course speedboat race" --seed 141 -o Bay

Open **Spring/Boards.html** to move a flag or **Bay/builds/run-001/Water Race.html** to change a bend. Every pitch gets a playtest and a **design/Review.html** beside the game unless you ask for maps only. The project saves the words you type. You don't need a plugin or a separate AI account.

## Try a different kind of game

**[Pocket Worlds](ARCADE.md)** puts five little games on rotating boards. Run `python3 arcade.py gallery -o Worlds` and open **Worlds/Boards.html**. Turn the island, move a key, watch the route change and download the cartridge. For three new golf holes, try `python3 arcade.py new golf --title "Cloud Club" --seed spring -o Club`.

**Wakebreak** bends a river while you steer. Open [Water Race.html](Water%20Race.html) in a browser. Pick a gate, move it, try a bend and click **Download .gbc**. That file is your game. Save the JSON too if you want to keep editing. Everything runs locally.

**Highwater** lets you turn a little island in your hand. There are five islands and fifteen missions. You can change the maps, give the camera a new opening shot or let Codex make a campaign from scratch.

## Hear what you made

[Give the game its own sound](SOUND.md). Use `python3 start.py sound Beacon --record` to edit the score and hear the original in PyBoy. Save a JSON copy and rebuild with the changes. For the golf game, open **Spring/design/Review.html** and pick a hole to hear it. Try `python3 start.py sound Spring --record`. Save a JSON copy and choose **Load music** in **Spring/Boards.html** to hear your tune while you play.

Island, race, flight and dungeon builds include **Listen.html**. Run `python3 start.py mix "path/to/game.gbc"` on a verified build to compare music and effects. See [how to score a flight or a dungeon](SOUND.md#score-a-flight-or-a-dungeon) for examples.

## More prompts for Codex

> Read SKILL.md. Make me a two-island Game Boy Color game called Blue Bay. Give me a sunrise fly-in, a glider and a boss. Use seed 855. Write a little tune that comes back when I find a key. Play through the game and show me the ROM, logbook and audio recordings.

When you like the first island, try this.

> Keep my opening and the boss. Expand Blue Bay to five islands in a fresh folder. Give me a mountain crossing by cable car and a storm to fly through. Check that all fifteen missions play through.

For a racing game, try this.

> Read SKILL.md and make three speedboat courses. Start with wide turns at sunset. Give me a tricky night race with a sharp left just before the finish. Play all three, show me the screenshots and record a 15-second clip.

The instructions are in the folder. You don't need to install a Codex extension or connect an MCP server.

## Try it yourself

Run these commands from this folder. Python 3.12 is the simplest setup. The first build may need internet access to get NumPy, Pillow and PyBoy. If the installed packages are compatible, the launcher uses them. Otherwise it sets up a private .workshop folder with uv or pip.

To prepare for offline use, run `python3 start.py prepare` once while you’re online. It installs the tools in .workshop, checks the linked cartridge code and boots a race in PyBoy. You can run it again to check the setup. Use the same folder on the same computer. When moving to another computer, unzip a fresh copy there.

For repeatable builds, keep your project JSON, kit and package versions together. Pillow versions can draw different edge pixels. The cache checks the rendering libraries before reusing a view.

Build Highwater with one command.

    python3 start.py

Make your own two-island campaign. Use letters, spaces or the digits 1–5 for a title up to 16 characters long. All 16 fit on the cover (the cartridge header stores the first 15).

    python3 start.py new "Blue Bay" --count 2 --title "BLUE BAY" --seed 855

Grow it. Turntable copies your existing boards into a new project and puts three islands between them. You can also grow one island at a time with --count 3, 4 or 5.

    python3 start.py expand "Blue Bay/maps" "Big Bay" --count 5 --seed 91

Edit a map and run these to check the routes and play through the result.

    python3 start.py check "Big Bay/maps"
    python3 start.py build "Big Bay/maps"

Open **builds/run-001/Logbook.html** inside your project. Pick a mission, then select a thumbnail or press the arrow keys. The screenshots come from that run. The .gbc beside it is the game. Each build gets a new numbered folder. The game filename includes the island count and the first eight characters of its SHA-256 hash. That helps emulators keep different builds’ saves separate.

Use --maps-only with new or expand for a quick draft. Use --no-play to skip the emulator. You'll still get a cartridge and a route plan, and you won't get a verified replay or logbook.

## Look inside a cartridge

Open **Inspector.html** in the build folder. Press Rotate, choose a camera, then click the island. You can see which little 8 × 8 square the cartridge used, where it lives and which other squares share the same pattern. Choose a pickup on the map to follow it through a turn. **Save view** exports the 160 × 128 terrain under the camera. The viewer reads that terrain from your compiled game. Sprites and menus appear in the game itself.

Open **Check a turn** under the map to compare consecutive angles. Try **Largest change** to find the step where the most pixels change color. Pick a bar to inspect another step. The last angle wraps to the first. Switch landmarks or lenses and compare again. A large change might be genuine movement. Use the gameplay recording and camera benchmark to check timing.

## Check a turn

    python3 start.py bench "Highwater.gbc"

Use your ROM’s actual filename. Add `--island 2` to check just the second island. The test starts from a blank save in PyBoy, turns both ways and checks the visible ground against the tiles in the cartridge. It prints the time in video frames and saves camera.json, the buttons it pressed and screenshots. See [Making islands](MAKING.md) for how to read the results.

## Record a clip

Replace Game.gbc with the path to your new ROM. The recorder plays the game in PyBoy and cuts a 15-second clip with the game’s own audio. It uses FFmpeg for MP4. Without FFmpeg it makes a silent GIF. Use a fresh output name for each take.

    python3 start.py reel "Game.gbc"
    python3 start.py reel "Game.gbc" -o "Second take.gif"

## How to play Highwater

On the cover, press Start to play. Left and right switch islands. Select shows the chart. Use A to pick an island there, then Start on its cover. Press Start again to skip the opening.

- Walk with the D-pad. Hold B and tap left or right to turn. Hold those buttons to keep turning. B and up or down change the view.
- On Highwater, hold A to follow the guide. After your first key, hold B and tap A to fly. Tap A over an open path to land. You can finish the first island on foot.
- At a rotating bridge, turn until the crossing opens. On Glass Mountain, stand at the dock and press A to ride.
- In a storm, hold B and tap A to launch. B and up or down change altitude. Hold A to brace against the wind. Release it, then tap A at the gate to dock.
- Against the Wyrm, line up the shot with B and left or right. Tap A when it turns gold. Losing a duel lets you retry with your keys.
- Press Start to pause. A opens the local map and medal goal. B resumes. Select while paused asks if you'd like to leave. During play, Select toggles the walking guide.

For a clean view, pause with Start and press Up. Turn with left or right. A toggles automatic rotation. Use up and down to frame the shot, or hold Select and move left or right to pan. Tap Select to see each voyage’s colors. B returns to help. Start resumes the game.

Clear every island in your voyage to open Night Voyage. Finish that to open Sky Trials, where each ring needs the right altitude and facing. Press B on a cover to cycle through unlocked voyages. Medals are optional.

Clears and medals save automatically. You can pick up at an unfinished island. For a fresh start, press Select twice from a cover, press A, then hold A and Start on the confirmation screen. This clears all voyages. B cancels. Keep a copy of your save before changing maps. Different campaigns have separate save identities.

## What's in the kit

Read [Making islands](MAKING.md) for the map format, camera limits and tests. [Making a water race](RACING.md) covers course files and the scanline renderer.

This is a local preview. Use Game Boy Color hardware or a compatible emulator. One or two islands use 2 MiB. Three to five use 4 MiB. Both island sizes use MBC5 with 8 KiB of battery RAM. Wakebreak fits in 32 KiB and remembers scores until you turn it off. Only changes to the cartridge code or its built-in art require GBDK.

Original code and example art are MIT licensed. Keep the [license](LICENSE) and see [credits](NOTICE.md).


## Try the experiments

[Compare the Sunspire scenery, count sprites, test a ghost recording and measure Mothlight turns](experiments/README.md). All four run without a ROM.

## Check a copied release

After copying an offline kit, verify its receiving folder:

```sh
python start.py release-check "/path/to/copied kit" --out "/path/to/receipt.json"
```

File verification uses only the Python standard library and does not install game tools. The folder must contain `Start Here.html` and a complete `SHA256SUMS.txt` inventory. The check verifies every listed file, rejects extra or missing files and symlinks, and checks local `href`, `src`, `poster`, and `srcset` targets in every shipped HTML page, including nested or unlinked review pages. Relative links may climb to a parent inside the kit. HTML `base href` is rejected rather than interpreted. It reads the files again before writing a receipt outside the kit. Existing receipts are never overwritten.

The receipt states the limits: CSS and script resources, fragment targets, embedded data/blob URLs, browser execution, native replay, and hardware are untested by this command. Open the copied kit and exercise its players and exports separately.
