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

For a playable example, copy `examples/starfall.json` into a new folder as `Starfall/1.json`. Run `python3 start.py build Starfall -o StarfallBuild`. Watch the opening camera follow the gold trail between the two bridges. Then move one of the five stars and adjust the camera shots to show where you hid it.

Try **Highlands → Hill shading → Vista** in Terrain. With **Aerie** scenery the sun fits into two rows of tiles, so its outline stays round as the floating castles and mountains move past it. Check the live render or play the ROM to see the result. The quick sketch shows the layout.

For JSON, set `"shading": "vista"` on `"terrain": "highlands"`. Add `"cutaway": true` to trim trees when their crowns would block the start, a pickup, the gate or a marked trail. Trees on ice maps keep their shape. Use `^` for trees and `T` for towers.

Choose **Strata cliffs** for exposed rock under the grassy uplands. In JSON, set `"shading": "strata"` on a highlands map. The steeper coast and stone bands share the terrain depth buffer, so they turn and occlude with the island. Actor feet follow the same surface. Vista and Fields keep their existing appearance. Try `examples/tidal-crown.json` for a small island with coves, ruins and three waterfalls.

To see soft patches of light bend over the hills as you turn, add `"shading": "fields"` next to `"terrain": "highlands"` and rebuild. If you've made a night map, use the same setting there. Remove `shading` to bring back the original ground texture.

For waterfalls, copy `examples/cascade-reach.json` into a fresh folder as `Cascade/1.json`, then run `python3 start.py build Cascade -o CascadeBuild`. In Terrain, choose the **Waterfall** brush and the edge facing the sea. Paint raised ground beside water. Paint ground over the source to erase it.

In JSON, add `"waterfalls": [{"x": 6, "z": 4, "edge": "east"}]`. You can place up to four on highlands maps. Use `north`, `east`, `south` or `west`; the adjacent cell on that edge must be water. Sources must be ground, trail or rock at height 1–3. Use the same entries in a matching night map. The curtains and splash pools rotate with the terrain and disappear behind nearer hills. With Aerie, Garden, Glacier, Tempest or Caldera scenery and no `inkSets` override, the water flows through up to four background tiles at settled ground compass views. Other palette choices retain static falls. Cliff edges and bridges stay fixed. If the densest four tiles leave a reachable camera view’s visible falls entirely static, the compiler balances those slots across camera views. Otherwise it keeps the denser flow. Some waterfall pixels remain static within this budget. A tower pennant that qualifies for animation keeps those four slots, so the waterfall stays still in that view. Turns and upper camera lenses show the static geometry. Existing maps keep their appearance when this field is omitted.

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

Choose **Landmarks → Stone ruins** in Terrain to replace houses with hollow stone arches and towers with octagonal lookouts. Their side walls, windows and caps turn with the island. The arches are scenery: `H` and `T` still block walking, and `>` remains the exit.

For JSON, add `"landmarks": "ruins"` to a highlands map. Keep the same setting on a matching night map, or omit it to retain the existing houses and towers. Copy `examples/rosewatch.json` into a fresh folder as `Rosewatch/1.json`, then run `python3 start.py build Rosewatch -o RosewatchBuild`. Rosewatch includes the waterfall geometry described above. The mesh is baked into the cartridge's ordinary terrain tiles; it doesn't add sprites or runtime polygon drawing.

### Moving sea

Add `"water_motion": "swell"` for restrained traveling crests. Use a perspective camera and Aerie, Garden, Glacier, Tempest or Caldera scenery, without an `inkSets` override. Smaller crests near the horizon and longer foreground crests share the existing eight water tiles. Only complete water cells animate, so the shoreline stays fixed. Keep the same setting on a matching night map. Omit the field to keep the original ripple pattern. Like waterfall motion, this runs at settled ground compass views. It adds no sprites, ROM banks or native transfer work.
