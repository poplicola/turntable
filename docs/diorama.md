# Two little islands

Run `python3 make.py diorama` in the kit folder. Open the new folder under Games and try game.gbc in a Game Boy Color emulator. You can watch the same cartridge play in playthrough.gif.

**Double Back** sends you over a bridge, around the bend and back under your own footsteps. **Harbor Bell** asks you to find a path across open water and call a boat home.

Press Left or Right at the title to pick an island. Start plays it. Select on a title switches between the story and a timed race. While you're walking, Select shows the next step and Start shows the controls. Progress lasts until you switch the game off.

## Give these instructions to your AI

> Read SKILL.md. Run the diorama example. Show me the two places where I cross the same square at different heights. Then make a new island where I have to walk under a bridge before I can get on top of it. Use an original character and give me one clue at the start. Play it through, check both crossing screenshots and give me the ROM.

## Build an overpass

In Turntable.html, open Map editor and choose DOUBLE BACK from the starter menu. Open Build an overpass. The direction you pick is the high road. Put the middle on a trail with a walkable square on all four sides. The editor sets up the two approaches. Check that each end still connects to your path.

For JSON, start with the overpass example. Its center is `{"x":7,"z":7,"axis":"x"}` in the crossings list. Coordinates start at zero in the top left. The center uses = at height zero. The neighboring tiles along the top road need height two or three. The lower road needs zero or one. Use perspective with terraced terrain. You can have up to three crossings. You can't turn onto the other floor from inside an arch.

## Let the tide out

Try HARBOR BELL. Hold B and tap Right. Watch the white water turn to sand. On a trail at height zero, choose **Low tide at** and set the angle. A group of these squares makes a sandbar. Keep a patch of solid ground on either end so players can turn again. See [the small tide example](tides.md).

## Send a signal

In Story & radio, enter ABA in the radio code field. A sounds a short note, B a long one. Tap the three buttons in order at the exit. A wrong button leaves your progress intact. You can also use a compass code like WNES. Pick one alphabet and use up to five letters.

## Draw an ending

Add two lines of ending text for each picture, up to three pictures. Choose **Add ending art**. Use one PNG for the whole scene or one per page. **Fit art** crops and simplifies a larger image. Check the result before you save.

To keep your own pixels, draw at 160 × 112 and use opaque colors. Each 8 × 8 square gets one palette of four colors. You have seven palettes and 240 distinct tile patterns. Repeat a patch of water or sky to save space. Use a perspective island with cinema enabled and a Meadow, Frost or Ember theme.

You can also add the pictures from the command line. This example assumes your island has two ending pages.

```sh
python3 make.py postcards island.json dusk.png night.png -o illustrated.json
python3 make.py illustrated.json
```

The new JSON carries the pictures. Keep your original PNGs for editing.

## Give the player a second way through

Under Link islands into a journey, add two to four untimed maps. Optional race times gives each island its own deadline in seconds. For the two examples, try 18, 20. Use a time from 1 to 255 per island. Leave the box empty to skip the race.

If the final island has ending pictures, you can give players a different last picture for finishing a race from the first island. Picking the last island at the title still shows the regular ending. You can retry a missed deadline.

```sh
python3 make.py journey first.json illustrated.json -o Games/Trip --race 18 20 --prize moon.png
```

The regular playthrough checks the story. Play the timed route too before you share it. Leave enough time to correct a wrong turn.
