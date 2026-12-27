# Turntable Field Kit

If you have **Start Here.html**, unzip the folder and open the page. Try Flightway. Click the picture, choose **Watch run** and let the plane pass a ring. Tap an arrow to take over. Drag the time slider back and try another line.

The player runs the compiled cartridge. The editor's sketch, route guide and music preview are planning tools. Use **Play cartridge** to check the game you're about to give someone.

Use the **Field guide** for a walkthrough. **Open a .gbc** checks and runs a cartridge you exported. It stays on your computer. A browser that supports standard gamepads can use the D-pad or left stick. Release the buttons once before you start. The right face button is A and the bottom one is B.

## Rescore a game

In **Sound studio**, pick one of the ten games. Try a different lead, press **Play** and compare with **Hear original**. **Save music only** gives you a small file and a command to rebuild the example. For an existing remix, use the Project folder you're editing. [Keep your levels and change the music](SOUND.md).

## See the opening

Choose **Watch intro** on Far Vale, Kitefall or Ice Harbor. The camera plays through the full approach and pauses after landing. Press Resume to explore. **Watch run** skips ahead to show a solution.

To make an intro replay or capture the last 15 seconds of the opening from a cartridge, run these commands in a kit folder with Horizon source.

    python3 Horizon/start.py play "Games/Far Vale.gbc" --run opening -o Intro.html
    python3 Horizon/start.py reel "Games/Far Vale.gbc" --run opening -o Intro.mp4

For MP4, install FFmpeg. Use Intro.gif for a silent loop.

## Make a game with AI

Open the kit folder in Codex. If you made your own kit, open the folder with start.py and the kit together. Choose **Use AI** on the start page and pick a game. Edit the prompt and copy it into chat. Each game has a separate draft in the current tab. Copy it before closing the tab or if your browser restricts local storage. Nothing is sent from the page.

## Make one change

| Open | Try this | What to save |
| --- | --- | --- |
| Flight School | Drag a ring in the second course. Test all the routes. | A route project and a new Flightway cartridge |
| Island Studio | Move a key. Change the opening line and draw your hero. | Two to five islands with the same hero |
| Lantern | Add a wall that changes where you first see the moth. Walk the route. | A first-person dungeon with up to five nights |
| Water Race | Move a gate toward the outside of a turn. Try to clear it at speed. | Three courses in one speedboat game |
| Make a Game | Make a short round of haunted golf. Put a crate puzzle after it. | A board game or a collection of up to 15 stages |
| Atlas Studio | Paint the ridge and compare how it looks at full speed. | Wind Atlas and three custom landscapes |
| Vale Studio | Give the fox a glider and a different route. | An editable map with artwork and colors |
| Frozen Coast | Change the ridge around the stars. | An Ice Harbor map for the Python tools |
| Storybook | Change a guide’s gift and reroute the journey. Play both paths. | A branching quest and a story file |
| Terrain | Paint the coast, raise a hill and choose two points for an opening shot. | A map or a voyage of up to five islands |

Save a project inside the editor to come back to it. The **Project** links under the pictures give you the original inputs for the Python tools. Browser saves and Python inputs sometimes use different formats.

**Save playable HTML** bundles the cartridge with the emulator so someone can play it in a browser. It leaves out your editor files, button recording and battery save. The **.gbc** is the file to use with a Game Boy Color emulator or a compatible cartridge. A game that uses battery memory still needs a **.sav** download to keep your progress between browser sessions. Save in the game before you download it.

## Rebuild any of the nine projects

Place the Project ZIP alongside start.py and run the following commands in that folder. You can use the unzipped game folder in place of the ZIP.

    python3 start.py remix "Bell Hollow.zip" -o MyGame
    python3 start.py remix MyGame/Project -o SecondTry

Open MyGame/Play.html. Edit the JSON in MyGame/Project before running the second command. Each output gets a fresh folder.

## Try one example

    python3 start.py example
    python3 start.py example "Far Vale" -o Fox

The first command lists the nine games. The second builds just one. Open **Fox/Play.html** and choose **Watch intro** or **Watch run**. Edit **Fox/maps/1.json** and run `python3 start.py remix Fox -o SecondFox` to play your version. Use a fresh output folder each time.

## If you have the source

Open the folder containing `start.py` in your AI coding tool. Give it access to files and a terminal. Here's a starting prompt.

> Read SKILL.md. Make a three-route flying game called Rainbird. Make the last flight a tight slalom. Give takeoff and a missed ring different sounds. Build it, fly it and show me the third route in a playable replay. Keep the project so we can edit it.

Or use Python 3.12. The launcher creates a local environment if it needs one. Run the first command with a connection. Pick fresh names for output folders.

    python3 start.py prepare
    python3 start.py flightway Rainbird --title RAINBIRD --seed 46
    python3 start.py hangar --project Rainbird -o "Fly Rainbird.html"

Open **Fly Rainbird.html** and try **Play cartridge**. To build all nine examples and the editors yourself, run `python3 start.py kit Field` and open **Field/Start Here.html**. This takes longer because the engine plays the examples and checks the stages for the browser editor. Add `--short` if you'd like three stages per Maker setting.

You can make the tools separately, too.

    python3 start.py coast
    python3 start.py lantern
    python3 start.py maker
    python3 start.py editor
    python3 start.py hangar
    python3 start.py sound

## Write a quest

    python3 start.py quest Summer --terrain highlands
    python3 start.py story Summer -o Storybook.html

Choose an island in Storybook. Change what the locals say and where each guide goes. **Download .gbc** gives you a game right away. **Save story** keeps the maps and dialogue. To verify both paths, replace Story.json below with the name of that download.

    python3 start.py story-build Story.json -o SecondDraft

Open Watch-auto.html and Watch-alternate.html in SecondDraft/builds/run-001. They play the two routes with the revised story.

## Check the package

    python3 start.py verify-kit Field --quick
    python3 start.py verify-kit Field

The quick check compares the kit files with Files.json. It checks the links, source ZIPs, cartridge headers and the game embedded in each player. The full check builds every example again and compares the ROM and controller recording. Use the same engine version you built the kit with. Files.json catches accidental changes. It does not identify the publisher.

## Draw an island

Use **Shape an island from a seed** for a repeatable layout. Try the lagoon, then a switchback with the same number. Add up to four more islands. The first sets the hero, item art and opening. With four or five islands the guides visit them in different orders.

Save the voyage before you write the story. To build from the offline Terrain page, put your saved Voyage.json beside start.py and run

    python3 start.py terrain-build Voyage.json -o Adventure

In Adventure, open **Play.html** or **Other guide.html**. Use **Storybook.html** to change what happens on each island. The story download includes the map files. If you repaint the terrain, build a new editor for the new maps.

For a live preview, use the local editor.

Run `python3 start.py sculpt`. It opens a temporary local page on this computer. Choose **Tour two points**, tap A in the camera controls and choose a walkable square on the map. Do the same for B. Try the three lenses. The terrain preview shows the landscape before the engine fits it into Game Boy Color tiles.

**Build cartridge** draws all the views and has PyBoy walk the route. Open **Play game** and choose **Watch run** to see the opening and try the route yourself. Save the map and cartridge before ending the session. The local page stops after an hour of inactivity. The session's build files are temporary.

To sketch without starting a server, run `python3 start.py sculpt -o Terrain.html`. Save the map and run the following in the folder containing start.py, substituting the path to your file.

    python3 start.py check 1.json
    python3 start.py build 1.json -o Windward

The first build goes into **Windward/run-001**. Open **Watch.html**. The numbered folders keep your earlier builds.

## Bring in a map from the original Turntable

From the Horizon directory of the full repository, try the example below. You can also pass up to five compatible map filenames in order.

    python3 start.py port ../examples/moonfall.json -o Moon
    python3 start.py port ../turntable/castle.json -o Castle

This converts playable **daytime maps** into a new campaign. It keeps the original files intact. Read **Changes.txt** before treating the result as a new edition of the game. It restages the camera, translates supported backing tracks and can replace illustrated postcards with the text ending. Older quest scripts and existing saves stay with the original game. Multiple islands need compatible hero and item art. Try `--maps-only` first to check the conversion or `--terrain highlands` to change the ground.

## Give someone the controls

From the folder containing start.py, use the full path to a verified ROM. In these commands, replace `Game.gbc` with that path. Use `--run alternate` for the second guide on a branching quest.

    python3 start.py play "Game.gbc" --run auto -o Watch.html
    python3 start.py cart "Game.gbc"

**Watch run** follows the tested button presses. **Play cartridge** starts fresh. A button press during playback hands you control. Rewind three seconds or drag the slider before taking over. Some test routes finish by going back to the menu to check that the game remembered the win.

Choose **2 players** to share one cartridge on one screen. One player gets the D-pad and Start (arrows and Enter). The other gets A, B and Select (X, Z and Shift). You can share a keyboard or connect two standard gamepads. Press and release a button on each pad to join. **Swap pads** trades jobs. This works best in games where one person steers and the other handles actions.

For a cartridge with battery saves, save in the game first. **Keep checkpoint here** stores up to three copies in this browser for this exact ROM if browser storage is available. Use **Save progress** to download a .sav file before switching browsers or moving the game.

To show someone where you got stuck, pause and expand **Save or play a run**.

- **Playable replay** gives them the game and your button presses in one HTML page. Share it only if you're comfortable sharing the cartridge.
- **Playtest sheet** shows nine frames from the last six seconds and the buttons held in each one.
- **Save run** stores just the inputs and a cartridge fingerprint. **Open run** needs the identical cartridge. Runs that start with a private save can rewind locally but can't be exported.
- The player keeps recent rewind points in memory. Seeking far back can take a moment. Pause the player for single-frame controls. When the slider has focus, the arrow keys move one frame. Press X or choose Take over to play. Runs over 300,000 frames are too long to export.

Reopen a saved run from the command line, or cut its last 15 seconds into a video. Shorter runs keep their actual length. To stop at an earlier moment, add `--end-frame 1200` with the frame you want. MP4 needs FFmpeg. Use a .gif name for silent output.

    python3 start.py play "Game.gbc" --run "Run.json" -o Replay.html
    python3 start.py reel "Game.gbc" --run "Run.json" -o Try.mp4

Browser playback uses mGBA. The command line records in PyBoy. A recording of button presses can differ slightly between emulators. The handheld checklist from **cart** records what you observe on hardware separately.

Read [Playtesting](PLAYTEST.md) to compare two versions blind, [the AI guide](SKILL.md) to build with an assistant or [Companion](COMPANION.md) for optional local MCP tools. See [credits](NOTICE.md) for the player licenses.

## Optional browser test

With Playwright and a browser installed, run this command from the source folder. Use a new output folder. Replace chrome with webkit or chromium for those browser builds.

    node tests/field.cjs Field Feedback chrome

The browser stays offline. It checks the links and plays every example. It steps one frame backward and forward, takes over, makes a different move, then checks the resulting picture against both the saved controller file and a playable replay. The output folder contains the recordings, test sheets and a list of the cartridge hashes. These recordings include copies of your games.

## How Far Vale became Ember Wood

I asked Codex to make an autumn forest, hide a single star behind a ridge and open with a sweep toward it. The first landing in the replay fails. The fox has to fly around the peak to reach a clearing.

Open **Remix/Play.html** and choose **Watch run**. Take over with an arrow. To see the original, open **Play/Far Vale.html**. From the kit folder with Horizon source, try this.

    python3 Horizon/start.py remix Remix/Project.zip -o MyForest
    python3 Horizon/start.py play "Remix/Ember Wood.gbc" --run Remix/Run.json -o Crossing.html

The first command gives you an editable copy with an automatic route. The second replays the recorded flight on the exact cartridge it came from. An edit changes the cartridge, so record a new run after changing a map.
