# Making a water race

Open **Water Race.html** in a browser. There’s nothing to install. Pick one of the three courses, click a gate and choose a lane. The two sliders control the bend going in and coming out. Moving the exit also changes the approach to the next gate.

**Preview course** shows the scenery and where the gates go. Click **Download .gbc** and play in a Game Boy Color emulator to check the steering and timing. **Save JSON** keeps all three courses editable. You can reopen that file in the editor. Unsaved changes stay in the tab until you close or refresh it.

## Sound

Pick a soundtrack per course. **Match the light** changes the score when you change the scenery. **Listen** previews the tune. Use **Gate**, **Miss** and **Finish** to check the signals. To try [your own melody](SOUND.md), enter notes and press Tab. Set the tempo or write a short cue in **Write a melody**. **Use melody for gate** echoes the first three sounding notes an octave higher when there’s room. Save the JSON before closing the editor. **Undo** restores the previous score if you switch to **Silent** or **Effects only** by accident.

## Play

Use left and right to pick a course. Press A to race. Steer between the red and yellow flags. L and R tell you which way to move. OK means you’re lined up. Hold A to boost or B to brake. Press Start to pause and B to leave a paused race.

Clear the required number of gates to advance. More gates beat a faster time. Time breaks a tie. Best runs last until you turn the game off.

## Work with Codex or a text editor

From the folder containing start.py, run the first command to make a fresh project. Edit Rapid Bay/courses.json or replace it with the file you saved in the browser. The second command builds a new ROM and plays all three courses.

    python3 start.py race "Rapid Bay" --seed 74
    python3 start.py race-build "Rapid Bay"

To build straight from a saved file, run `python3 start.py race-build "Rapid Bay/courses.json"`. Omit the seed when creating a project to start from the original example. Each numbered build includes the game, its checksum, a standalone course editor, Races.png, the button sequence in inputs.json and a score report in results.json. The test drives through the center of each gate at cruising speed. Try boosting through the sharper turns yourself.

| Field | What to put there |
| --- | --- |
| name | 1–15 uppercase letters, numbers or spaces |
| light | sunset, ice or moon |
| need | Number of gates to clear, from 1 to the course length |
| music | Optional theme or custom score. See [Sound](SOUND.md). |
| speed | Cruising speed from 12 to 28. Start around 16. |
| gates | 3–20 lanes. 0 is far left, 2 is center and 4 is far right. |
| bends | One more number than gates, from −46 to 46. Negative bends go left. |

Keep three entries in the file. For a first course, start in lane 2 and move one lane at a time. Save the full-width crossings for the last course.

## What the cartridge does

Channel draws a wide scene once. The Game Boy changes its horizontal scroll after each line. The horizon moves as a unit. The river below it curves more in the distance. Steering changes how the near bank slides past. Two tables take turns feeding the screen so a partially drawn curve never has to go live.

The flags and boat are sprites. The game projects the flags onto the same curve it uses for the banks. A small transfer animates six water patterns. The three skyline designs share a tile map. Only the patterns that differ need to change.

If you edit the C code or built-in art, use GBDK 2020 4.6.0 to link a fresh template. Keep a copy of the old channel/runtime.json. Replace it with the new file, rebuild your project and regenerate any standalone editors you’re using.

    python3 -m channel.link /path/to/gbdk new-runtime.json
    python3 start.py editor "Fresh editor.html"
