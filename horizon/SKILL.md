---
name: turntable-islands
description: Create and verify original Game Boy Color island adventures or scanline racing games with Turntable. Compose original music, design sound effects, inspect tiles and record gameplay.
---

# Turntable

Run commands in the folder containing start.py. Read README.md and MAKING.md. Keep the user's edits and previous builds. Pick a fresh output folder for new or expanded campaigns.

## Give each game its own sound

Read SOUND.md before making a game. Include original music and effects by default. Respect a request for quiet, explicit mute settings and any music or cues the maker has already supplied.

1. Write a short sound brief in the project. Pick the feeling, pace and one sound players should recognize with their eyes closed. Name the action that needs the clearest feedback.
2. Use the `music` field in the maps or courses. A new campaign or seeded race comes with a three-note call. Listen to it. Keep or rewrite it to fit this game. Match its key to the backing. Bring back part of it in the pickup or clear cue. Make danger easy to distinguish from success. Leave room for effects.
3. Give each area a reason to sound different. Vary the arrangement for quiet exploration, flight, a boss or the last stretch of a race. Keep a recognizable thread between them. Check that automatic choices fit the game. Preserve the creator’s settings on edits.
4. Build and play. Read audio.json, open Listen.html and sample the WAVs from the actual cartridge replay. Check the opening, a quiet passage, an action cue under load and the ending. Run `python3 start.py mix "path/to/game.gbc"` on the verified build. Open the new Listen.html in mixes. Compare the music, effects and game mix at the same cue. Check the close pairs of cues listed on the page, especially rewards followed by movement. Play the retry take when present and check that the warning leaves time to react. Test pause and resume in an emulator. Listen for swallowed cues, harsh attacks, unintended silence and distracting repetition. Change the score and replay it if needed.
5. Tell the maker what you heard and what still needs listening. A meter or an event log alone can’t judge a mix. If you can’t listen, say so and give them the recordings. Include Listen.html alongside the ROM and logbook. Use MP4 for clips with sound.

## Racing games

Read RACING.md. For a visual editor, open Water Race.html. To build a project run `python3 start.py race "Rapid Bay" --seed 74`. Edit Rapid Bay/courses.json, then run `python3 start.py race-build "Rapid Bay"`. Inspect the new run’s Races.png and results.json. Check all three courses for visible gates and a reasonable difficulty curve. Open the generated Water Race.html if the user wants to keep editing. A browser export needs a separate playtest.

## Island games

1. Start small unless the user asks for a full campaign. Run `python3 start.py new "Blue Bay" --title "BLUE BAY" --seed 855 --count 2 --maps-only`. Replace the name and seed to suit the game. A fixed seed reproduces a layout in this version.
2. Edit the numbered JSON in the new maps directory. Keep the same terrain in night. The matching sky file describes rings above that terrain. Run `python3 start.py check "Blue Bay/maps"`. Correct any errors before rendering.
3. Run `python3 start.py build "Blue Bay/maps"`. If the user asks for more levels, run `python3 start.py expand "Blue Bay/maps" "Big Bay" --seed 91 --count 5`. Expand copies the original levels and builds the result.
4. Use the exact run folder printed by the command. Check replay/verified.json, inspect the screenshots in replay/play.png and open Logbook.html. Show the user the game and logbook. Mention what you tested. A route check alone can't demonstrate a clear.
5. For a camera or art change, compare equivalent screens side by side at 160 × 144. Look for broken coastlines, merged paths, illegible prompts and pickups behind scenery. Keep the more readable version. Test again after changing maps or code.

No hardware write or publication is part of this workflow. Treat the kit as a local preview. Use original artwork and keep the MIT notice.


## Inspection and recording

For a camera or speed change, run `python3 start.py bench "path/to/island.gbc"` and read camera.json. Compare the same island, direction and lens. Use Inspector.html in the build folder to see the terrain, tile reuse and palette choices. Open Check a turn, choose Largest change and look at both frames. Confirm any visible jump in gameplay. The logbook shows actual gameplay. For a short recording, run `python3 start.py reel "path/to/game.gbc"`. Check the rendered frames before sharing. Tell the user which ROM and folder to open and which tests ran. Keep emulator results distinct from hardware tests.
