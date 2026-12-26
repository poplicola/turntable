# Making islands

A generated game includes a [score you can edit](SOUND.md) in the numbered day, night and sky maps. Open Listen.html in the build folder to hear a pickup, a takeoff and a duel.

## Start with a map

The numbered day files in islands are editable. Copy that folder into your project or start with the generator. Files sort by name, so keep them numbered 1.json through 5.json. Use one island for a standalone game or two to five for a campaign. The first one supplies the opening movie and cartridge title.

A map has 15 rows of 15 characters. Coordinates start at zero in the upper left. x increases to the right and z increases down. Keep a water border. The matching heights grid sets the height of each tile. A walking route can climb one step at a time.

| Symbol | Meaning |
| --- | --- |
| ~ | Water |
| . or = | Open ground or path |
| @ | One start |
| * | One to five pickups |
| > | One gate |
| + | Bridge |
| ^, #, T, H | Tree, rock or peak, tower, house. Scenery blocks walking. |

Use gather for any order, sequence for reading order, or ferry to take one item home at a time. A bridge bearing of 0, 1, 2 or 3 means north, east, south or west. Leave a dry landing between locked spans. A tram uses two aligned stops and clear path tiles between them. The builder renders a gap and counts the ride toward walking distance.

Keep the hero, item and art consistent across the campaign. For a simple edit, change title and story.intro. Copy the example's two short lines. The Game Boy screen fits 20 characters per line. Choose names the game's font can display.

## Build up the difficulty

The generator looks for routes in different distance ranges and checks bridge turns separately. The two-island version includes the opening and the boss. The three-island version adds bridges. Four adds flight through a storm. Five adds a cable-car crossing before the storm. Highwater was designed by hand, so a shorter route can still ask you to dodge attacks or change height.

For day-only play, copy just the numbered day files into a new folder. If you add night, include a matching night file for every island. Share the terrain, bridges, tram, heights and scenery. Move the start, pickups and gate around on open ground. Change the objective or add a signal at the exit.

Sky Trials need a matching sky folder and a complete night voyage. In sky/1.json, each [x,z] pair places a ring. Use L or H for height and N, E, S or W for facing, one letter per ring in the order you'll fly them. A lower wind value makes gusts arrive sooner. Stay within 96–255 ticks. A record adds 81 bytes per island by sharing the day terrain.

Set `"flight": 0` inside `cinema` for a glider from the start. Use a positive number to unlock it after that many pickups. Hold B and tap A on solid ground to take off. Steer with the arrows and press A to land on clear ground. Bridges do not allow takeoff. Add `"medal": "land"` to the map to reward landing and include it in the automatic test flight.

## Camera and storage

The perspective renderer draws the landscape on the computer before you play. On the cartridge, the game streams tile data for the angle you choose and draws moving objects over it. The ground camera has 128 views. On a single island the builder tries 128 views for Survey and Sky separately. It keeps 64 full views for a lens if the terrain is too dense or packing would change more than 64 pixels in one view or 32 on average. Larger campaigns have 32 views per upper lens. Zoom transitions and the opening use extra projections. Leave views at 128 and camera at perspective.

For grassy slopes and shadows that stay put as you turn, set `"terrain": "highlands"` on a perspective map. The heights grid still controls where you can walk. Give each hill a low shoulder around the summit and run the path over it. Use `garden` or `aerie` scenery for green hills.

To see soft patches of light bend over the hills as you turn, add `"shading": "fields"` next to `"terrain": "highlands"` and rebuild. If you've made a night map, use the same setting there. Remove `shading` to bring back the original ground texture.

Try `python3 start.py build mosswater -o Mosswater` to play two examples. Follow the fox across the river and collect three keys on each island. Hold B and tap right on the first island or left on the second to line up the bridge.

A campaign stores each island in 47 terrain banks. A single island uses 56 more banks for extra camera views and still fits on a 2 MiB cartridge. Every square inside the 13 by 13 shoreline can be walkable. The ground camera tracks up to 175 positions, including six bridge markers. Encounter sites share positions with the paths. For wide maps, the builder uses the spare bit in the color attributes to store some of the sprite placement data. The higher cameras keep positions for the entire grid.

See islands/1.json for a sunrise approach. Only the first day island gets shots. Start at lens 0 on a walkable tile. Finish at lens 2 when using a dive. The flight value is the number of pickups required to launch. Use 0 for immediate flight and null to stay on foot.

## Build and inspect

The first build renders up to five islands in parallel. If you’re running on a small machine, set TURNTABLE_JOBS=1 to run one at a time. The next build checks the cached files before reusing them. Changing the terrain or the renderer triggers a fresh render.

Each build includes Inspector.html. Pick Ground, Survey or Sky to see the views stored in your ROM. The box marks the starting camera. Dimming in the pattern bank means that view doesn’t use the slot. Local patterns travel with a view. The rest come from dictionaries shared across angles. On a single island, 64-view lenses carry all 240 patterns in each view. During a 128-view turn, Survey can replace 112 patterns per frame. Sky can replace 128 because it only needs 16 rows while turning. The four compass views keep the full map. Campaigns also share patterns across views.

You can regenerate a viewer from a compatible Turntable Islands ROM. Use a new output name.

    python3 start.py inspect "Game.gbc" -o "My island.html"

The viewer embeds the terrain art. Keep that in mind if you share it.

## Measure camera movement

Run `python3 start.py bench "Game.gbc"` with the path to your Islands ROM. Look under benchmarks beside the cartridge. The JSON lists how many video frames each turn took from the button press, how long you waited for the first angle change, and how long each subsequent angle stayed on screen.

A ground turn visits 128 angles. Survey and Sky each visit 64 or 128 on a single island and 32 on a campaign or older cartridge. When you hold a turn through an open bridge or sandbar, a 128-view upper lens stays on the aligned view for one extra frame. The report marks a lens unavailable if the level won't let you zoom at the starting position. The pixel check skips sprite rectangles and the bottom two text rows. It checks movement at the start of the level. Play through to check later encounters.

## Verify your work

The checker estimates the route, including walking or flight moves and quarter turns. The route plan in routes.json doesn't include the timing of wind, attack animations or button releases. The game can guide you along another valid path. You can still look for a shorter route.

The build drives the ROM in PyBoy with button inputs and reads game state to choose the next action. Check replay/verified.json for the ROM hash and mission count. The recorded buttons and screenshots are in replay. An automated clear doesn't tell you if a first-time player will understand the game.

To run the regression tests in a Python 3.12 environment with requirements.txt installed, use the following command.

    python3 -m unittest discover -s tests

If you change runtime C or headers, use GBDK 2020 4.6.0 to create a fresh template. Give the new file an unused name.

    python3 relink.py --gbdk /path/to/gbdk -o custom-runtime.json
    python3 start.py build islands --runtime custom-runtime.json
