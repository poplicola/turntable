# Make a first-person dungeon

In **Mothlight**, a gold moth is waiting down the hall. Walk up to it, or try calling it all the way to your lamp with **A**. Rescue the others and find the arch. It'll turn green when they're all safe.

## Play

Use left and right on the title screen to pick a night. Press **A** or **Start** to enter.

| Button | In the vault |
| --- | --- |
| Left or right | Turn a quarter turn. Hold to keep turning. |
| Up or down | Walk forward or back up. The white arrow on the map shows which way you're facing. |
| A | Shine the lamp straight down a hall. It calls the nearest moth or burns away a red briar. Walls and locked arches block the light. |
| B | Ask for a move. Press B again to hide the guide. |
| Start | Pause. Start resumes, A restarts the night and B returns to the title. |

The number by the boot counts steps, turns and successful calls. Try to match **par**, the fewest actions needed to rescue every moth and reach the arch. Sometimes backing out of a hall saves two turns. The game marks a guided trip and keeps your best unguided score until you turn it off.

At the river, **B** replays that night. Press **A** to move on, or to return to the title after the last night.

## Make your own

Run these from the folder containing `start.py`. Use a fresh folder for the first command. To get a different floor plan, change the seed.

    python3 start.py depths Cloister --title "MOON GARDEN" --seed fern --count 3
    python3 start.py depths-check Cloister
    python3 start.py depths-build Cloister

The first command makes **Cloister/depths.json** and plays through a Game Boy Color ROM in PyBoy. Add `--maps-only` to wait on the build. Edit the JSON, check it and rebuild. Each build gets a numbered folder under **Cloister/builds**. If you've saved a copy elsewhere, you can pass its full filename to either check or build.

One floor can host one to five nights. Keep the walls in the same places, then move the entrance, arch, moths and briars. You can also change the music and light. Pick **dusk**, **tide** or **dawn** for the light. Game and night names take up to 12 uppercase letters, digits or spaces.

Here's a tiny game you can save as **Hall.json**. When you see the briar, press **A** to clear it. Walk through the moth to the arch.

```json
{
  "title": "NIGHT TIDE",
  "nights": [
    {
      "name": "PARLOR",
      "light": "tide",
      "music": "crystal",
      "rows": [
        "#########",
        "#>!M.O###",
        "#########",
        "#########",
        "#########",
        "#########",
        "#########",
        "#########",
        "#########"
      ]
    }
  ]
}
```

Each map is nine characters wide and nine rows tall. Leave a solid border. Connect the paths and keep the total to 35 open squares, including the ones with an object or entrance on them.

| Mark | What to put there |
| --- | --- |
| `#` | Wall. Let the game choose the artwork. |
| `W`, `L`, `V`, `R` | Wall with a window, lamp, vine carving or rose window. |
| `.` | Path |
| `^`, `>`, `v`, `<` | Your starting square and direction. Pick one. |
| `M` | Moth. Include at least one. |
| `!` | Briar. Use up to six moths and briars combined. |
| `O` | One exit arch. Leave a way to reach every moth before it opens. |

**Music** uses the [same notes and cues](SOUND.md) as the other games. For Mothlight, the opening call should feel like a bell in an empty hall. The pickup answers it higher. A briar breaking gets a short hit. Try `"music": "effects"` to hear just those cues, or `"music": "off"` for silence.

## Check the result

**depths-check** explores every position, direction and remaining set of objects you can reach. It checks for a way out from each one. The on-screen guide uses the same routes, so you can take a wrong turn and still get a useful hint.

A regular build runs the cartridge through each night. Look at **play.png** for screenshots and open **Listen.html** beside its audio folder. **inputs.json** records the buttons and **checkpoints.json** records what happened. **verified.json** gives the par, route and frame counts. If you use `--no-play`, you'll get the ROM and its checksum without the emulator checks.

## How the view moves

The builder casts rays through the map to draw the columns, overhead ribs and reflections on the floor. A quarter turn uses ten views. A step uses six to ten, depending on the number of passages. Backing up plays the same camera positions in reverse.

The 8 MiB MBC5 cartridge holds four views per graphics bank. Each view has 240 tiles, their color choices and space for eight projected positions. The Game Boy draws the moths, briars and lamp as sprites. It loads the next view into the hidden video bank and changes banks every two screen refreshes during a move. At line 96 it switches to the map and controls.

For changes to **depths/vault.c** or **runtime/score.h**, use GBDK 2020 to link a new fixed bank. Keep your old **depths/runtime.json** and put the new file in its place before rebuilding.

    python3 -m depths.link /path/to/gbdk new-runtime.json
    python3 -m unittest discover -s tests -p test_depths.py

## Open an authored dungeon in Lantern

Open your saved map directly in the offline editor:

    python3 start.py lantern --project examples/moon-abbey.json -o Moon-Abbey.html

You can pass a project folder containing `depths.json` instead. Lantern keeps the authored title, seed, walls, music and all one to five nights. Increasing the night count copies the last available night when the project has no further templates; you can edit that copy or undo it. Without `--project`, Lantern still opens its generated three-night game.
