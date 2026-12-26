# Pocket Worlds

Open **Boards.html** from the preview download. Pick **Echo Vault**, click **Key 1** and click an empty tile. The number of turns updates. Click **Step** to walk the new route one move at a time. Or click **Play here** and try it yourself. Turn on **Sound** for a browser preview of the score.

Click **Download .gbc** to play your edit in a Game Boy Color emulator or on a compatible cartridge. Click **Save JSON** too. You can reopen that file in the same editor. This all happens in your browser, even offline.

If a stage has no solution, try raising the turn limit or moving a piece. You can still save the JSON. The editor waits until every stage has a solution before it lets you download the game.

## Make your own cartridge

From the Horizon folder, run one of these commands. Pick a new output folder each time.

    python3 arcade.py gallery -o Worlds
    python3 arcade.py new golf --title "Stellar Putt" --seed spring -o Spring
    python3 arcade.py new slide --count 15 --seed winter -o Freight

The first makes all five games, with three stages each. The second makes three new golf holes. Try a different word after `--seed` to change the layout, or leave it out for the original courses. The last makes 15 crate puzzles in three acts. The generator solves each candidate and looks for progressively longer solutions. It reports an error if it runs out of candidates.

Use `--title` on a single game to change the name on the cartridge. Use up to 16 letters, digits and spaces. You can also open **Game title & stage colors** in the editor to rename it. The field labeled **Stage name** changes just one level.

Open **Boards.html** in the folder you just made. The preview reads the actual views and figures from your ROM. **Show route** illustrates the solution. To see the game running, play the **.gbc** or watch **game.mp4** if you have ffmpeg installed.

## On the handheld

On the title screen, press Left or Right to pick a game, A for instructions, B to turn the board or Start to play. In a stage, hold B and tap Left or Right to rotate. The D-pad follows the camera.

| Game | Command name | How to play |
| --- | --- | --- |
| Echo Vault | `vault` | Find the keys and reach the arch. The red marks show where guards will move. A waits one turn. |
| Cloud Nine | `golf` | Left and Right aim. Up and Down change power. A takes the shot. The green mark shows where you'll stop. |
| Star Mail | `flight` | Fly through rings in order and return to the arch. A switches height. A green ring means you're at the right height. Fly high to clear peaks. |
| Ember Watch | `tactics` | Defeat the guards and leave through the arch. Press A to hit an adjacent guard. Enemies alternate moving and striking. Hold B and tap A to heal once. |
| Frost Freight | `slide` | Walk into a crate to push it. Ice carries it until it meets a pad, a stop or the edge. Fill every pad. |

**Stuck?** Press Start, then A. The guide shows one shortest route and ignores moves that would take you off it. If you've already gone another way, the menu tells you that starting the guide will reset this stage. Pause and press A again to turn the guide off. Select retries the stage. Start then B goes back to the game menu.

On the title screen press **Select** to pick a stage. The game suggests the first uncleared stage. Use Left and Right to browse, then A to play. The cartridge saves a personal best for each board and marks a guided clear separately. A perfect clear uses the fewest possible moves without the guide.

To erase one record, highlight that stage, press Select and check the stage name. Press Start to confirm or B to keep it. Edits to a board or its move limit make the old record ineligible. The cartridge uses 8 KiB of battery-backed RAM. The browser preview doesn't save scores.

## Go beyond moving pieces

Edit **project.json** or ask Codex to do it. Try this prompt.

> Read ARCADE.md. Make three new golf holes with the seed orchard. Make the last hole climb twice before the flag. Keep the three holes solvable in two, three and four shots respectively. Give the last one its own drum pattern. Build it and show me a replay of all three.

Check the JSON before rendering and then make a new build.

    python3 arcade.py check Spring/project.json
    python3 arcade.py build Spring/project.json -o Spring2

For music, run `python3 start.py sound Spring/project.json` and see [SOUND.md](SOUND.md). In **Sound.html**, change a note and click **Save JSON copy**. In **Boards.html**, click **Load music** and pick that file. You'll keep any board edits you made in the meantime. Click **Sound** to listen, then **Download .gbc** to try it in an emulator.

**Open JSON** replaces both the boards and the music. For new terrain or patrol routes, build the JSON with `arcade.py` to get a matching editor.

A project is a JSON array of games. Each has a `title`, a `mode` from the table, and one to fifteen `stages`. Up to 15 stages fit in one cartridge. Titles and stage names take up to 16 capital letters, digits and spaces. Stage music overrides the game's default.

Use the style panel to change a game title or the colors of one stage. The optional `mood` is `original`, `daylight`, `dusk`, `nocturne` or `contrast`.

Each stage has a `name`, a `limit` from 1 to 99, a `start`, an `exit` and seven rows of `terrain`. Coordinates are `[column, row]`, from `[0, 0]` at top left to `[6, 6]` at bottom right before turning.

| Tile | Meaning |
| --- | --- |
| `.` or `0` | Flat ground |
| `1`, `2` | A step or two higher |
| `#` | Wall |
| `~` | Open water |
| `=` | Ice |

A putt costs one point of power per flat tile, two uphill and zero for one step downhill. A drop of two gives back one point. The cup catches a ball with at most one point left. A wall or water stops it on the previous tile.

- Vault takes one to four `keys` and up to two `guards`. Each patrol is a loop of four neighboring positions. Use an empty array for no guards.
- Flight takes one to five `rings` in order. The third value in each coordinate is 0 for low or 1 for high.
- Tactics takes one to three `enemies`.
- Slide takes one to three `crates` and as many `pads`. Set the exit to the first pad.

## Check a build

The builder uses a shortest-path search, then drives PyBoy from the title to the last clear using button presses. It checks the player's position after each move. **inputs.json** holds the controller recording, **play.png** shows checkpoints, and **audio.wav** records the handheld sound. **solved.json** ties the route to the ROM and the original project. For a blind comparison, see [PLAYTEST.md](PLAYTEST.md).

To check a downloaded cartridge on its own, replace Game.gbc with its filename.

    python3 start.py bench Game.gbc
    python3 start.py reel Game.gbc

The first compares a full turn each way with the packed views and saves a frame count for each step. The second makes a 15-second clip with sound if ffmpeg is installed, or a silent GIF otherwise. Neither command reads or writes your battery save.

Each stage has 64 views. The packer keeps 42 common tiles in one VRAM bank and streams up to 214 local ones per view. It reuses horizontal and vertical flips. If a custom scene still exceeds that budget it merges patterns using the colors they'll actually display. The board, pieces, camera, guide and score run on the cartridge. A browser or Python handles the expensive search and art preparation before you play.

If you edit the C runtime, run `python3 arcade.py relink --gbdk /path/to/gbdk -o new-runtime.json` and compare the result before replacing `cabinet/runtime.json`. Ordinary game edits don't need GBDK.
