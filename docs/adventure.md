# Make a game with more than one place to go

Start with a ROM you can play. Open the Turntable folder in your coding agent and try this.

> Run python3 make.py castle and show me the playtest. Make a copy of its adventure.json. Turn the Foundry into an icehouse. I want to push a crate around a corner to get the ice machine going. Play it again and show me the difference.

Or run `python3 make.py salvage` for a short flight game. Hold B and tap A to take off. Fire with A. Move after a hit to get through the next shield, then hold B and tap A over a clear spot to land. On foot, collect the keys and walk through the gate.

## Look around before building

Open Turntable.html and choose **Adventure** → **Try Clockwork Castle**. Select Brass Foundry and press **Preview**. Choose **Survey**, focus on the crate and drag the scene to rotate it. Watch for a column blocking the pressure plate. **Sky** shows the whole area.

Choose **Edit map** to return to the same room. You can restore the last five removed areas while the page stays open. Save the Adventure JSON before reloading. Preview shows a still frame. Play the ROM to check moving objects and collision timing.

When you change the theme, check for a custom `colors` object. It can override the new palette. Remove those overrides in your copy if you want the theme’s default colors.

## What goes where

The source has two lists, `worlds` and `quests`. Put two to five maps in play order, then give each one a matching quest. An empty object is fine for a quiet stop. Each map uses the gather rule, keys, a perspective camera and 32 turns per lap. Leave timers, radio codes and illustrated endings to the other game modes.

Use coordinates from 1 to 13. Count from the left and top with the outer water border at zero. Put each prop on its own clear tile. For instance, a box at [5,10] and a plate at [8,8] can make a nice first puzzle.

```json
{"crate":[5,10],"plate":[8,8],"lift":[7,6],"rain":true}
```

| Field | What it does |
| --- | --- |
| keeper | Stand on or next to this person and tap A. Take longer reach with A or an extra heart with B. |
| dialogue | Five lines for the name, offer, reply, switch result and hint. Use up to 20 capital letters, spaces or digits 1–5 per line. |
| crate and plate | Walk into the box to push it. Back away and tap A to reset it. |
| lift | Wait until the moving platform is down to cross its tile. |
| guard | Give a patrol 1–5 hits. Set the two patrol endpoints on the map. Attack from nearby with A. |
| projectile | The guard aims at a spot, then fires. Move off the ring. |
| airbattle | Give the map a patrol and set cinema.flight to 0. Take off, fire, then land. With projectile enabled, change positions to break the shield. |
| rain and night | Add drifting rain and changing mist or keep the scene dark. Night takes priority over mist. |
| direct | Go straight into this area after the previous ending. Leave the opening shot list empty. |

## Test the whole thing

Run `python3 make.py adventure my-game.json --verify -o first-run`. Pick a fresh folder each time. Open `first-run/test/proof.png` to see the choices, battles and endings. The verifier plays with the D-pad and buttons. For the other keeper choice, rebuild with `--gift heart` and a fresh output path. Both routes use the same ROM. You can also run `python3 make.py pad first-run '["b","a"]' --checkpoint choice -o other-choice` to see the conversation. See test/checkpoints.json for other places to start. The visual_checks list in report.json flags tall scenery and pairs of props that may be hard to tell apart at ground level. It uses the map and internal game state. It can't tell you if a new player will spot the route.

To compare builds, run `python3 make.py blind first-run second-run -o round-one --focus "Which teaches the puzzle better?"`. Give a fresh reviewer only the judge folder. After they score both versions, record their scores and reason with `python3 make.py vote round-one --scores 4 3 --judge ai --reason "A shows the plate before the first push."` Use the scores they actually gave.

Run `python3 make.py clips first-run --buttons first-run/test/buttons.json -o movies` for three 15-second clips. You'll need FFmpeg.

## Saves

Run `python3 make.py play first-run/game.gbc --resume` each time you want to keep playing. Press Start (Enter) after an ending to save the next area and your keeper gift. Leave off `--resume` to practice from the beginning without changing your checkpoint.

Starting over after the finale goes back to the first area. At a saved title, press Select (Backspace) to open the erase prompt. B (S) cancels. Press Start and A together to erase.

The player keeps the last two checkpoints under `~/.turntable/checkpoints-v1`. Moving or renaming the ROM keeps your progress. Changing the ROM starts a separate game. Only one window can save to the same game at a time. If the newest checkpoint is damaged, the player tries the previous one. It leaves other emulators’ saves alone.

On hardware, an Adventure uses a 2 or 4 MiB Game Boy Color cartridge with 8 KiB battery-backed RAM.

A changed source file can change the save ID. Back up your save before trying an edited cartridge. Run `python3 make.py deploy-check first-run` for a local check. It replays a private copy to the ending and checks that either checkpoint can restore the final area. It also checks that two broken records start a fresh game. It never reads your own saves or writes to a cart.

## Try faster turns and a smaller cartridge

For a smoother spin at the widest zoom, check **Fast sky turns** in the editor or set `"fastSky": true` in that area's quest. Hold B and press Up to zoom out, then hold B and Left or Right. The first turn still loads a full view. On a continuous spin the game can reuse tiles and show a new angle every frame instead of every other frame. Walking and close views use the standard timing.

A busy sky view can need more than 120 fresh tiles. The compiler keeps the art intact and uses standard turns for that area. Look in `report.json` under `sky_turns` for area numbers.

For a three-area game, try the 2 MiB option in the editor or run `python3 make.py compact first-run -o pocket`. It stores repeated tile patterns once. You can keep Fast sky turns on. Try it in all three areas of Star Salvage. If your game needs more room, the editor offers the 4 MiB version. Keep it or turn off fast turns in a few areas and rebuild.
