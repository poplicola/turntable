# Would you play one more round?

Try a short run first. Hand the game to someone who's never seen it. Let them make a move before you explain anything.

    python3 start.py pitch "A lighthouse keeper discovers a city underwater. Ten missions." -o Beacon

Open **Beacon/builds/run-001/Play.html** for controls. Play the **.gbc** next to it in a Game Boy Color emulator. The page also has a small puzzle. The clues are on the victory screens. Enter the letters on the page to read the extra ending there.

## Pick a starting game

Try a short phrase like “mini golf” or “boat race”. The command matches keywords locally. The words also set a repeatable seed. Use `--game` to choose the rules yourself.

| Try this | Game | How long? |
| --- | --- | --- |
| A lighthouse keeper with a flying part | island | 2–15 missions in the combinations below |
| A branching island quest with two guides | quest | 2–5 islands |
| A first person dungeon | depths | 1–5 nights |
| Flying a plane through rings | flightway | 1–6 routes |
| A speedboat race | race | 3 courses |
| A Pocket Worlds gallery | gallery | All five games with 3 stages each |
| A stealth puzzle | vault | 1–15 stages |
| Seven holes of mini golf | golf | 1–15 holes |
| A ring flight game | flight | 1–15 stages |
| Turn-based tactics | tactics | 1–15 stages |
| Push crates on ice | slide | 1–15 stages |

    python3 start.py pitch "A moonlit putting green" --game golf --title "Stellar Putt" --count 7 --seed spring -o Spring

Use **flightway** to pilot a plane over a landscape. Use **flight** to fly on a rotating board. The five board games start with three stages unless you give a number. A word or a number works for the board seed. Use a number for islands and boat races. Name a single board game with `--title` or put the title in quotes, like `'A golf game called "Stellar Putt"'`. Use up to 16 letters, digits and spaces. The game shows the whole title. Emulators that read the cartridge header see the first 15 characters. The gallery and race have fixed titles.

Boards and races save your idea in **prompt.json**. Check that file before sharing the folder.

## What changes on the islands?

`pitch` picks a local template by keyword. It tries up to three routes per island, checks the maps and runs the game in PyBoy. You can pick the template yourself with `--arc`. Without a match, you start with the lighthouse.

| Try this | Arc | What you'll do |
| --- | --- | --- |
| A lighthouse keeper in the fog | beacon | Light the way and turn the island to reveal a sandbar |
| A cloud post office | post | Fly the mail route and bring cards to the gate one at a time |
| A lunar train | rail | Ride a cable car and catch the last train before time runs out |
| A hot volcano | forge | Repeat a signal, fly through gusts and face a wyrm |
| An alpine detective | case | Follow clues in any order and solve a compass lock |
| A cozy orchard | garden | Pick a path through the leaves and send a message instead of fighting |
| A polar rescue | frost | Turn the island to radio the search party |

Each template has its own art, music choices, route map and ending. A shorter trip can skip parts of the route. For an idea outside these seven, ask Codex to rewrite the maps using [Making islands](MAKING.md).

- Try `--title "FOG BANK" --seed 855` to pin the name and layout. Use up to 16 letters, spaces or digits 1–5.
- Ask for 2, 3, 4, 5, 6, 8, 9, 10, 12 or 15 missions. Ten gives you five islands by day and five new jobs on the same islands at night. Fifteen adds five sky trials.
- Try “no boss”, “no music” or “silent” in your premise. Choose `--pace gentle`, `steady` or `tight` to adjust music tempo and timed challenges.
- Add `--maps-only` to edit first. Run `python3 start.py build Beacon/maps` when you're ready. A new build gets its own numbered folder.

Your words stay in **brief.json** and **Notes.txt**. Read them before sharing your project. Edit the numbered files in **maps** to change the game. The brief records the starting choices and selects the route map and ending art on a rebuild. If you change the number of pickups, check the opening line in `story.intro` too. If you move the start or a pickup, check the walking direction on the second line. The teach revision recalculates it. The player guide reads the pickup count and rules from the map. It needs a story ending on each daytime island for the letter puzzle.

## Playtest one decision

What happens if you make a turn harder? Pick a verified project and see where the driver starts missing gates.

    python3 start.py pitch "A boat race" --seed 74 -o Inlet
    python3 start.py assess Inlet --focus harder
    python3 start.py iterate Inlet --focus harder --stage 2 -o Round1

**Assess** compares the stages without building a new game. It tells you why it picked one and which test it would run. Use `--json` for the full plan. Leave off `--stage` to take its recommendation. Stage numbers start at 1.

Open **Round1/Lab.html**. Click the replay button to line up the change on both screens. Switch the sound above each game. Use **Sync** to check another moment. With ffmpeg installed, you can open a full 60 fps recording. The page also plays offline at 20 fps with the same game audio.

Each version gets a complete playthrough in PyBoy and another run with a fresh save. The scripted player reads game state and presses buttons. It can't tell you when a turn first became visible or how a cue sounded. Try the game yourself before drawing a conclusion.

- **Race** drives at full throttle twice. The first run waits until the last third of each approach to steer. The second turns earlier. Open *Which way did I miss?* to replay a miss and the same gate on the retry.
- **Flightway** boosts and banks late, then tries earlier turns with braking. Check the height and side of a miss. The ring size, speed and qualifying score stay fixed.
- **Pocket Worlds** turns the board and checks a solved route and, where possible, a detour. The move limit stays put. In golf, compare the same test putt on both boards. A green ring marks the landing and an orange × marks a block.
- **Dungeon** uses the lamp at every opportunity. Compare that run with a shortest route when both fit in a minute. Open *Walk or call?* to check the cost of either move at a particular sightline.
- **Islands and quests** test the first guided walk after a quarter turn. At a meeting, the player releases A, previews both guides and chooses the first. Later missions and dialogue stay intact.

The putt diagram, missed turns and lamp choices appear on the replay page. Look in **session.json** for the change and measurements. Each **Trial** folder includes the controller inputs from boot, screenshots and recorded game audio.

### Pick the next test

Use `--focus layout` to change the path or `--focus lesson` to introduce a move earlier. On islands, a lesson changes the opening shots. Use `--focus harder` or `--focus gentler` to change the difficulty through the layout. Try `--focus recovery` to test a mistake on a board, boat course or flight. If there's no safe edit for that stage, let the tool choose another or change the focus.

With no focus, the first test tries a layout on boards, boats and flights, or a lesson on islands and in dungeons. Later tests use the ballot request when there's a majority for one. Otherwise they favor stages that haven't had that test. You can override the stage and focus at any time.

### Get a vote and keep the winner

The only folder to share is **Round1/comparison/judge**. The key and your notes stay private. Ask a fresh reviewer to play both games before looking at **Compare.html**.

**Judge.html** has the ballot. If **Play A** and **Play B** are available, they open offline players. Use the arrows, Enter for Start, X for A and Z for B. The downloadable cartridges work in a Game Boy Color emulator too.

    python3 start.py select Round1 vote.json -o Kept
    python3 start.py assess Kept
    python3 start.py iterate Kept -o Round2

Use the downloaded ballot's filename. List multiple ballots together after **Round1**. A strict majority for A or B rebuilds the chosen project, checks its cartridge hash and replays the challenge. The inputs, display frames, audio and measurements have to match.

Read **Kept/selection.json** for the observations and test history. If a majority requests the same next test, the tool tries it on that stage first. Freeform comments stay in the report for you to consider.

A tie, split or rejection leaves both projects in **Round1**. No winner gets created. To stick with the original and test a new idea, try `python3 start.py iterate Round1/Current --focus lesson -o Round2`. The trial remembers the other layout without counting your choice as a vote.

## Try one change

Open **design/Review.html** in the build folder. Choose a mission. Look at the screenshots, listen to the cues and jot down what happened. The times come from the controller replay. A first-time player may take longer. Choose **Get a prompt for Codex** to turn that note into a request to test the same moment in a fresh build. You decide when to share it.

    python3 start.py revise Beacon --focus teach -o Guide

This copies the tested maps into **Guide**, changes the first lesson and plays through the new build. The original stays put. Unchanged views are reused from its verified render cache when present. Add `--note path/to/note.json` to attach your saved observation to **Guide/revision.json**. You pick the change yourself.

| Focus | What it changes |
| --- | --- |
| teach | Try leading with the walking direction or the guide button |
| opening | Start on the first pickup or, if already there, the exit |
| gentler or tighter | Change time pressure or, on a puzzle route, the radio code length |
| peaceful | Swap a boss for a radio puzzle |
| effects | Keep the action sounds and turn off the music |

The island version of `revise` needs a verified pitch project. If you've edited the maps since the last test, build them again first.

## Get a second opinion

Give a friend or an independent agent just **Guide/comparison/judge**. The file **key.json** stays with you. Have them play A and B with fresh saves before looking at the recordings. They can open **Judge.html** for a ballot. The page hides build order and filenames. The games can still show their titles. For similar builds, keep the title the same so it won’t give the change away. The page pairs shared day, night and sky trips, including each ending when both recordings reached it.

    python3 start.py verdict Guide/comparison vote.json

Use the downloaded ballot's actual filename. For several players, list each file after the folder. A strict majority chooses input 1 (Beacon) or 2 (Guide). A tie, a split or a majority for Neither returns `null` for winner_input. Read the observations before deciding what to keep.

You can also compare two builds of the same kind of game. This works for islands, dungeons, races, flights and Pocket Worlds. To compare two runs of one project, pass the numbered folders.

    python3 start.py blind Beacon/builds/run-001 Beacon/builds/run-002 -o Test

## How do I try another version of the golf game or boat race?

Using the Spring project from above, try this.

    python3 start.py revise Spring --focus tighter -o Summer

Open **Spring/design/Review.html** to see each hole and hear the last putt. Summer has the same holes with less room for mistakes. The solver checks that you can still finish. For a different challenge, move the flag in Boards.html, save the JSON copy and rebuild with `python3 arcade.py build project.json -o Fall`.

    python3 start.py pitch "A boat race" --seed 74 -o Bay
    python3 start.py revise Bay --focus gentler -o Harbor

For a race, **gentler** lowers the gate requirement. **Tighter** increases it. On a Pocket Worlds board those two settings adjust the move limit. Both kinds of game also accept **effects**. You'll need a verified build folder for each, including the saved project file. Browser downloads by themselves lack the replay data.

## Check the engine after a change

Run this from the Horizon folder. It makes one game for each island story, each board game, the gallery, a race, a quest, a dungeon and a flight course. Every build plays through the ROM and checks the number of stages and the cartridge checksum against its review. The test prints a JSON line per game and a command to reproduce any failure.

    python3 tests/soak.py

To check just two games with a fresh seed, compare every turn and keep the projects for a closer look, try this.

    python3 tests/soak.py --game golf --game beacon --seed 87 --turns --keep Trial

Use a new folder each time. Without `--keep`, the test uses temporary folders. Add `--rounds 3` to vary the seed, pace and length. Race courses use a different camera and skip the turn check. Automated clears tell you whether a route works. You still need a player to tell you if they had fun.
