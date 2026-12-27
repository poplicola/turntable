# Making a water race

Open **Water Race.html** in a browser. There’s nothing to install. Pick one of the three courses, click a gate and choose a lane. The two sliders control the bend going in and coming out. Moving the exit also changes the approach to the next gate.

**Preview course** steers toward each gate. Switch between **Cruise**, **Boost** and **Brake** to see whether the boat can make a tight turn. This changes the preview only.

Click **Download .gbc** and play in a Game Boy Color emulator to try the turn yourself. **Save JSON** keeps all three courses editable. You can reopen that file in the editor. Unsaved changes stay in the tab until you close or refresh it.

## Sound

Pick a soundtrack per course. **Match the light** changes the score when you change the scenery. Try a different **Lead** or **Drums** setting. **Listen** previews the tune. Change **Racing** to **Title**, **Second pass**, **Third pass**, **Fourth pass**, **Victory** or **Final course** to hear those parts. **Gate**, **Miss** and **Finish** play the signals on their own.

The gate that gets you to the required score adds a two-part splash under your notes. To hear it, play the cartridge. **Gate** previews an ordinary crossing. To write a tune for all three courses, open courses.json in the [sound editor](SOUND.md#give-the-whole-game-a-tune).

To try [your own melody](SOUND.md), enter notes and press Tab. Set the tempo or write a short cue in **Write a melody**. **Use melody for gate** echoes the first three sounding notes an octave higher when there’s room. Save the JSON before closing the editor. **Undo** restores the previous score if you switch to **Silent** or **Effects only** by accident.

## Play

Use left and right to pick a course and press A to race. The arrow beside your boat tells you which way to steer. A check mark means you’re lined up.

You score when the center of the boat passes between the red and yellow posts. If the center lines up with either post, you miss the gate.

Choose **Traffic** in the editor to add one or two pace boats. Boost to catch them, or brake to let them pull away. They do not collide with you, affect gate scores, or determine a finishing rank. Older course JSON without a `rivals` field opens with clear water.

Hold A to boost or B to brake. The number and bar at the bottom right show your speed. Press Start to pause or resume, or B to leave a paused race.

Clear the required number of gates to advance. More gates beat a faster time. Time breaks a tie. Best runs last until you turn the game off.

## Work with Codex or a text editor

From the folder containing start.py, run the first command to make a fresh project. Edit Rapid Bay/courses.json or replace it with the file you saved in the browser. The second command builds a new ROM and plays all three courses.

    python3 start.py race "Rapid Bay" --seed 74
    python3 start.py race-build "Rapid Bay"

If the browser gave the file a number, keep its name. Use the same path for each step.

    python3 start.py race-build "race downloads/courses (1).json"
    python3 start.py review "race downloads/courses (1).json"
    python3 start.py revise "race downloads/courses (1).json" --focus tighter -o Rougher

The last command makes a harder copy and a blind comparison in **Rougher/comparison**. The tools match your saved file to a cartridge by checksum, even if another race was built in the same folder afterward. Rebuild after changing the JSON.

To build straight from a saved file, run `python3 start.py race-build "Rapid Bay/courses.json"`. Omit the seed when creating a project to start from the original example. Each numbered build includes the game, its checksum, a standalone course editor, Races.png, the button sequence in inputs.json and a score report in results.json. The test drives through the center of each gate at cruising speed. Try boosting through the sharper turns yourself.

To check the scoring boundary, run `python3 start.py bench "path/to/your-game.gbc"` with the ROM path printed by the build. The test passes the second gate one pixel inside a post and deliberately misses the third by touching the opposite post. If your course requires a perfect run, expect a loss.

Look in **benchmarks** beside the ROM for the screenshots, controller inputs and **camera.json**. The report lists each crossing, the speeds tested and the most sprites on any scanline.

| Field | What to put there |
| --- | --- |
| name | 1–15 uppercase letters, numbers or spaces |
| light | sunset, ice or moon |
| need | Number of gates to clear, from 1 to the course length |
| rivals | Optional pace boat count: 0, 1 or 2. Omitted means 0. |
| music | Optional theme or custom score. See [Sound](SOUND.md). |
| speed | Cruising speed from 12 to 28. Start around 16. |
| gates | 3–20 lanes. 0 is far left, 2 is center and 4 is far right. |
| bends | One more number than gates, from −46 to 46. Negative bends go left. |

Keep three entries in the file. For a first course, start in lane 2 and move one lane at a time. Save the full-width crossings for the last course.

## What the cartridge does

Channel draws the river three times, once each for a crest, a shadow and a sunlit stretch. The Game Boy picks a row from one of those maps for each line on the screen and slides it sideways to draw the bend. While it shows one set of rows, it prepares the next.

As you turn, the headlands slide past four times as fast as the sky. The palms, pines and lanterns grow in five steps as you approach them. Your wake follows the last eight positions of the boat. Moving reflections break up the light path on the water. Pace boats grow through four sizes as you catch them, and the closest shoreline landmark keeps priority when the scene is busy.

The flags follow the same curve as the banks. On the line where the game scores a gate, steering one step changes the distance from the boat to the post by exactly one pixel.

If you edit the C code or built-in art, use GBDK 2020 4.6.0 to link a fresh template. Keep a copy of the old channel/runtime.json. Replace it with the new file, rebuild your project and regenerate any standalone editors you’re using.

    python3 -m channel.link /path/to/gbdk new-runtime.json
    python3 start.py editor "Fresh editor.html"
