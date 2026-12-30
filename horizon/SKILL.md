---
name: turntable-islands
description: Build and verify Game Boy Color games for ModRetro Chromatic with Turntable. Make branching quests, rotating islands, low flights, first-person dungeons, arcade boards and water races. Compose original music, design sound effects, inspect tiles and record gameplay.
---

# Turntable

Run commands in the folder containing start.py. Read README.md and PLAYTEST.md. Python 3.12 is a good starting point. The launcher finds or installs the game tools. For offline use, run `python3 start.py prepare` while online to set up this folder and boot a test race. If setup fails, report the exact error. Use a fresh folder for each draft. Keep private details out of the premise because the project saves it.

## Start with the player's first decision

What will the player try in the first ten seconds? Your notes should include the goal, the feedback that shows it worked, the next harder choice and the payoff.

Pick one starting game. The pitch command matches a few keywords locally and runs the cartridge in PyBoy. Use `--game` to choose a different starting point. If the idea mixes genres, pick the closest rules and explain what you'll adapt.

- **Connected quest** · Read QUESTS.md. Try `python3 start.py quest Kitefall --terrain highlands`. Use four or five islands for a fork in the route. Change the guides’ dialogue so it explains their abilities. Use `python3 start.py story Kitefall` for the browser editor. Check both routes and the Logbook.
- **Free-turn maze** · Read [the panorama guide](panorama/README.md). For Mothlight's six-room compression, start with `panorama/afterglow.json` and run `python3 panorama/afterglow.py Night --gbdk /path/to/gbdk`. Check the room budgets in afterglow.py and review manifest.json after each build. The three-room example and the depths command use different packing.
- **Banked flight** · Read [Skyway](skyway/README.md). Use `python3 start.py skyway skyway/sunspire.json --scenery steady --preview FlightView` to check the camera before building. The [linked pair](skyway/linked/README.md) has its own route and chart. Both flight cartridges need the Wind-Atlas folder from the Horizon kit. For these flight and six-room builds, install the Horizon requirements, GBDK 4.6 and a C++17 compiler.
- **First-person dungeon** · Read DEPTHS.md. Use `python3 start.py depths LanternGame` or pitch with `--game depths`. Leave a line of sight to a moth at the start. Show what happens if the player calls it early. Use `python3 start.py lantern` for a maze editor.
- **Rescue flight** · Run `python3 start.py flightway Airlift --mission rescue`. Open it in Hangar with `python3 start.py hangar --project Airlift -o Rescue.html`. Read firmament/README.md for winch rescues, Alpine terrain and native frame inspection. Edit paired rafts and pads, save JSON, and rebuild with `python3 start.py flightway-build Airlift`. Test a low pickup, a delivery and a miss.
- **Low flight** · Read firmament/README.md. Use `python3 start.py flightway Bend --world-seed 317`. For a custom course run `python3 start.py hangar --project Bend -o School.html`. Judge a banking turn, a missed ring and a recovery in motion. For a rotating board with ring targets choose `--game flight`.
- **Island adventure** · Read MAKING.md. Try `python3 start.py pitch "A lighthouse keeper discovers a city underwater. Ten missions." -o Beacon`. Use `--arc` for one of the seven stories. Edit the numbered maps in Beacon/maps. Match the opening text to the pickup count and check the route map and ending in the replay.
- **Pocket Worlds** · Read ARCADE.md. Try `python3 start.py pitch "Seven holes of mini golf" --title "Stellar Putt" --seed spring -o Spring`. Open Spring/Boards.html. For a single game, choose golf, vault, flight, tactics or slide with `--game`. Each takes 1–15 stages with `--count`. Titles take up to 16 letters, digits and spaces.
- **Boat race** · Read RACING.md. Try `python3 start.py pitch "A three-course speedboat race" --seed 74 -o Bay`. Edit Bay/courses.json. The race and five-game gallery have fixed titles.

Give the player an early success and a visible reason to keep going. Teach one control where it's needed. Make movement, objectives or hazards change between stages. A new name and palette alone won't do that. Show a way back after a mistake.

An Island Studio save works directly with `sound` and `remix`. Use its JSON file in place of the editable project folder.

If the player gives you a Turntable Score file, apply it to the current editable project with `python3 start.py remix Draft/Project --score Tune.score.json -o NewTake`. Check that the stage order still matches. The score updates whole tracks by position. Keep the old project, compare both recordings and verify the edited game. Never replace the player's map with a sound editor's example map.

## Build depth you can judge on the cartridge

For a flight, open **Landscape** in Hangar. Start from Alpine lake for snow slopes or Rose gorge for a river canyon. Compose a clear foreground bank, a middle-distance landmark and a readable horizon before adding detail. Use Distance haze to separate them. Landmark occlusion lets a nearer passing landmark hide a farther target marker; it does not change target collision. Preserve the route's original score while testing visual edits.

Select the same target and **Inspect moment** on both versions. Save native PNGs for Landscape, Approach and Close target. For winch routes, also inspect Mid-transfer at a pickup and a drop-off. Check the passenger against the target, nearby scenery and the delivery foundation. Then watch equivalent native motion, including a bank, a slow approach and a lift. Smooth ground motion is optional; test raised faces and waterlines for distortion before keeping it.

Use one isolated copy per experiment. Keep the original JSON, exact ROM hash, native PNGs and a short matching recording. Give anonymized stills and motion to a fresh reviewer before revealing the change. Compare local reference footage for composition and motion cues without copying its art or audio. Reject a prettier still if the targets become hard to find, motion breaks or the native budget regresses.

Before handing over, save JSON, reopen it and compare the browser's Download .gbc with a fresh Python build of that exact JSON. Use `python3 start.py flightway-check rescue.json Download.gbc -o Export-check.json` to save exact source/cartridge evidence. Add `--player Play.html` to check the embedded ROM and tape, or `--play` for a fresh native controller replay. The replay is separate from a supplied recording and from manual play. Run Test all routes and a separate player-controlled session. Record missed approaches as usability evidence even when the automatic pilot clears the same route. Report emulator results separately from hardware tests.

## Give each game its own sound

Read SOUND.md before making a game. Include original music and effects by default. Respect a request for quiet, explicit mute settings and any music or cues the maker has already supplied.

1. In the project, write a short sound brief. Include the feeling, pace and one sound players should recognize with their eyes closed. Name the action that needs the clearest feedback.
2. Use the `music` field in maps, boards, courses, routes or dungeon nights. A new campaign or seeded race comes with a three-note call. Listen to it. Keep or rewrite it to fit this game. Match its key to the backing. Bring back part of it in the pickup or clear cue. Danger should sound different from success. Leave room for effects.
3. A quiet walk, a flight, a boss and the last stretch of a race should each sound different. A short motif can tie those scenes together. The arrangement should fit the game and respect the creator’s settings.
4. Listen to the opening, a quiet passage, a busy moment and the ending. Check pause and resume, warnings, repeated sounds and cues masked by music. For islands, races, flights and dungeons, use audio.json and Listen.html. Run `python3 start.py mix "path/to/game.gbc"` on a verified build to hear the music and effects separately.
5. For Pocket Worlds, listen to audio.wav and use design/Review.html to jump between stages. Run `python3 start.py sound Spring --record` to try other melodies or effects. If you can’t listen, say so and share the recordings. Tell the maker which sounds you checked.

The sound editor also accepts a map folder, courses.json or project.json. Browser playback approximates the chip. For Pocket Worlds, save a JSON copy and use Load music in the matching Boards.html to keep the board edits. Open JSON replaces the boards and music together. Save the combined JSON, rebuild it in a new folder and check the actual ROM.

## Play it before calling it ready

For a pitch, open design/Review.html beside the ROM. In a Pocket Worlds project that folder sits beside Boards.html. For any verified build, try `python3 start.py review Beacon` with the project folder. Check the first pickup, a hard turn, a mistake and recovery, a quiet moment and the ending. A successful replay confirms a route works. It can't tell you if a new player understands it.

For two comparable ROMs, use `python3 start.py blind First Second -o Test`. Give only Test/judge to an independent reviewer. Hide the change, your preferred version and the key. Ask for a specific moment from each game. If you can't get an independent review, say so. Keep untested categories marked as such. Never invent a vote.

For a controlled change on a verified project, try `python3 start.py revise Beacon --focus teach -o Guide`. It checks the source, rebuilds the game and prepares a blind comparison. For Pocket Worlds or a race, choose gentler or tighter. For example, `python3 start.py revise Spring --focus gentler -o Practice` creates Practice/comparison/judge. Keep Practice/comparison/key.json private.

After the reviewer returns a ballot, run `python3 start.py verdict Test vote.json` for a manual comparison or `python3 start.py verdict Practice/comparison vote.json` for the revision above. Keep what the evidence supports. Rebuild one change in a fresh folder, check the same moment again and repeat within the time budget. Report the ROM, editable files, actual controls, test coverage, tradeoffs and any remaining issues.

## Try the same decision twice

Read the playtest section in PLAYTEST.md. Run `python3 start.py assess Inlet` on a verified island, quest, dungeon, race, Flightway or Pocket Worlds project. Check which stage it recommends and why. Run `python3 start.py iterate Inlet -o Round1` or add `--stage 2 --focus harder` to test a specific decision. Other choices are layout, lesson, gentler and recovery. Recovery covers boards, races and flights.

**Round1/Lab.html** lines up the changed moment on both screens. Switch the sound as you watch the retry and check missed turns, blocked putts or lamp choices against the recording. The hypothesis, earlier votes and key stay private.

Give a fresh reviewer just **Round1/comparison/judge**. Ask them to open Judge.html, play both games before watching Compare.html and cite one moment from each. They can choose A, B, Tie or Neither and skip categories they couldn't test. A scripted result never counts as a vote.

Run `python3 start.py select Round1 vote.json -o Kept` with the returned ballot. List multiple ballots together. Only a strict majority for A or B gets a rebuilt project. Verify the cartridge and replay checks. Read **Kept/selection.json** and run `python3 start.py assess Kept` before iterating again. On a tie, split or rejection, review the notes and use Round1/Current to try a different edit. Report the tradeoffs and what still needs a player.

## Board games

To start directly from the editor, run `python3 arcade.py gallery -o Worlds` and open Worlds/Boards.html. For a single game, try `python3 arcade.py new golf --title "Cloud Club" --seed spring -o Club`. Check the first move and a hard stage. Use the **Game title & stage colors** panel for a name change across all stages.

Save JSON after editing a board. Run `python3 arcade.py build project.json -o Remix` with the downloaded file, then `python3 start.py review Remix`. Check solved.json, play.png, audio.wav and the new cartridge. A browser export needs its own playtest.

## Racing games

Read RACING.md. For a visual editor, open Water Race.html. To build a project run `python3 start.py race "Rapid Bay" --seed 74`. Edit Rapid Bay/courses.json, then run `python3 start.py race-build "Rapid Bay"`. Inspect the new run’s Races.png and results.json. Check all three courses for visible gates and a reasonable difficulty curve. Open the generated Water Race.html if the user wants to keep editing. A browser export needs a separate playtest. Keep the exact path for numbered downloads. After `python3 start.py race-build "race downloads/courses (1).json"`, run `python3 start.py revise "race downloads/courses (1).json" --focus tighter -o Rougher`.

## Island games

1. For a generated map set without a pitch story, run `python3 start.py new "Blue Bay" --title "BLUE BAY" --seed 855 --count 2 --maps-only`. Replace the name and seed to suit the game. A fixed seed reproduces a layout in this version.
2. Edit the numbered JSON in the new maps directory. Keep the same terrain in night. The matching sky file describes rings above that terrain. Run `python3 start.py check "Blue Bay/maps"`. Correct any errors before rendering.
3. Run `python3 start.py build "Blue Bay/maps"`. If the user asks for more levels, run `python3 start.py expand "Blue Bay/maps" "Big Bay" --seed 91 --count 5`. Expand copies the original levels and builds the result.
4. Use the exact run folder printed by the command. Check replay/verified.json, inspect the screenshots in replay/play.png and open Logbook.html. Show the user the game and logbook. Mention what you tested. A route check alone can't demonstrate a clear.
5. For a camera or art change, compare equivalent screens side by side at 160 × 144. Look for broken coastlines, merged paths, illegible prompts and pickups behind scenery. Keep the more readable version. Test again after changing maps or code.

No hardware write or publication is part of this workflow. Treat the kit as a local preview. Use original artwork and keep the MIT notice.


## Start from a Field Kit example

Use `python3 start.py remix "Far Vale.zip" -o Valley` from this folder with a copy of any Project ZIP. Open Valley/Play.html. Edit the files under Valley/Project and run `python3 start.py remix Valley/Project -o NewValley`. Use the project folder or its ZIP, never the compiled cartridge as a map source. A single island can use extra camera angles. Check the actual counts from bench. If a detailed view uses 64 headings, compare the art at rest before removing detail for speed.

## Hand someone the controls

For a verified game use `python3 start.py play Game.gbc --run auto -o Watch.html`. Substitute the actual ROM path. For another guide use `--run alternate`. Share the map files and a playable recording. With the Field Kit, the player can take over, rewind and send you back a Run.json. Reopen it on the identical cartridge. If you have [Companion](COMPANION.md), use play_game to inspect a decision and try a different input. A client with terminal access can use the CLI alone.

Check the ROM with `python3 start.py cart Game.gbc`. A successful replay in an emulator is separate from a test on hardware. Record what you actually tried. Never flash, publish or replace a save without permission.

## Inspection and recording

For an island or board camera change, run `python3 start.py bench "path/to/game.gbc"`. Compare the same view before and after the change. For islands, read camera.json. Use Inspector.html in the build folder to see the terrain, tile reuse and palette choices. Open Check a turn, choose Largest change and look at both frames. Confirm any visible jump in gameplay. The logbook shows actual gameplay. For a short recording, run `python3 start.py reel "path/to/game.gbc"`. Check the rendered frames before sharing. Your handoff should name the ROM, folder and tests. Distinguish emulator results from hardware tests.


## Show the opening

For an island camera sweep, use `python3 start.py play Game.gbc --run opening -o Intro.html`. Use `reel` in place of `play` with `-o Intro.mp4` to capture up to 15 seconds with sound. The normal solution skips ahead to gameplay. A player exported with `--run auto` includes **Watch intro** when there’s a camera sequence.

For a longer personal route, play from a fresh start and save the run in the browser. Keep its exact ROM. Use `python3 start.py play Game.gbc --run Run.json -o Route.html` with those filenames. Check the full replay in the browser before sharing it.

## Try one example

    python3 start.py example
    python3 start.py example "Far Vale" -o Fox

The first command lists the nine games. The second builds just one. Open **Fox/Play.html** and choose **Watch intro** or **Watch run**. Edit **Fox/maps/1.json** and run `python3 start.py remix Fox -o SecondFox` to play your version. Use a fresh output folder each time.
