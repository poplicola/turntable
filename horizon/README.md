# Turntable

Make a Game Boy Color game and try it on a handheld. The two examples take different approaches to moving through a scene.

**Wakebreak** bends a river while you steer. Open [Water Race.html](Water%20Race.html) in a browser. Pick a gate, move it, try a bend and click **Download .gbc**. That file is your game. Save the JSON too if you want to keep editing. Everything runs locally.

**Highwater** lets you turn a little island in your hand. There are five islands and fifteen missions. You can change the maps, give the camera a new opening shot or let Codex make a campaign from scratch.

## Hear what you made

[Give the game its own sound](SOUND.md). Both examples play original music and effects on the Game Boy Color. Try **Listen** in Water Race.html or open **Listen.html** after a verified build to hear a playthrough, one cue at a time. Run `python3 start.py mix "path/to/game.gbc"` on that build to compare music and effects or hear a mistake and a retry.

## Try it with Codex

Open the folder you unzipped and paste this into Codex.

> Read SKILL.md. Make me a two-island Game Boy Color game called Blue Bay. Give me a sunrise fly-in, a glider and a boss. Use seed 855. Write a little tune that comes back when I find a key. Play through the game and show me the ROM, logbook and audio recordings.

When you like the first island, try this.

> Keep my opening and the boss. Expand Blue Bay to five islands in a fresh folder. Give me a mountain crossing by cable car and a storm to fly through. Check that all fifteen missions play through.

For a racing game, try this.

> Read SKILL.md and make three speedboat courses. Start with wide turns at sunset. Give me a tricky night race with a sharp left just before the finish. Play all three, show me the screenshots and record a 15-second clip.

The instructions are in the folder. You don't need to install a Codex extension or connect an MCP server.

## Try it yourself

Run these commands from this folder. Python 3.12 is the simplest setup. The first build may need internet access to get NumPy, Pillow and PyBoy. The launcher uses installed packages, then tries uv if it's available. Otherwise it creates a private .workshop environment.

Build Highwater with one command.

    python3 start.py

Make your own two-island campaign. The title can have 1–16 capital letters, spaces and the digits 1–5. The cover shows up to 16 characters. The cartridge header stores the first 15.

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

Clear every island in your voyage to open Night Voyage. Finish that to unlock Sky Trials, where each ring needs the right altitude and facing. Press B on a cover to cycle through unlocked voyages. Medals are optional.

Clears and medals save automatically. You can pick up at an unfinished island. For a fresh start, press Select twice from a cover, press A, then hold A and Start on the confirmation screen. This clears all voyages. B cancels. Keep a copy of your save before changing maps. Different campaigns have separate save identities.

## What's in the kit

Read [Making islands](MAKING.md) for the map format, camera limits and tests. [Making a water race](RACING.md) covers course files and the scanline renderer.

This is a local preview. Both examples require Game Boy Color hardware or a compatible emulator. Two islands use 2 MiB. Three to five use 4 MiB. Both island sizes use MBC5 with 8 KiB of battery RAM. Wakebreak fits in 32 KiB and remembers scores until you turn it off. Only changes to the cartridge code or its built-in art require GBDK.

Original code and example art are MIT licensed. Keep the [license](LICENSE) and see [credits](NOTICE.md).
