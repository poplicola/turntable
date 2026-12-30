# Mothlight · Night Watch

[Play offline](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Play.zip) or [build the six-room game](#build-both-watches). If you're designing a new maze, start with the [three-room example](#original-three-room-edition).

## Second Watch · 4 MiB

Press **Up**, then **A** at the title. Left and Right pick a stage you’ve reached. Down opens the trials. Use Left and Right to see all three, including the Second Watch stage needed to open each one. For the original Night Watch, start with A. B cycles through the modes.

The six halls have different lighting, rescue orders and delivery rules. Follow the lit map pins. Each stage and trial opens with a plan for the arch. It stays up until you act. Your first move or call counts. While playing, the bottom line shows the current goal. When the bag is full, head back to the arch before calling another moth. To check the plan again, pause and press Right twice. In Forked Tide and Coal Run, deliver both gold moths before coming back for the blue one. In Forked Tide the second gold moth is on the left as you approach the crossing from the start. Last Ember reverses the trips. Bring the blue moth first, then the gold pair. Either gold moth can go in the bag first. You can walk through moths in every mode. Press A to collect a moth when the brackets turn green. In Second Watch and the trials, the lit pins show which moths you can call next. Night Watch still accepts any combination of colors. The shade moves faster on later routes.

Tap B to stun the shade. If you’re already turning, you have about 67 ms to release Left or Right while holding B. Press B and a direction together, or keep turning with B held, for fine aim.

Each stage ends at a nine-lamp gate. Move with the D-pad and press A to flip the selected lamp. A cross includes the four sides. An X includes the diagonals. A square includes all eight neighbors. The lines between lamps show which ones change together.

**Skip hints to earn a spare flash for the next room.** This works in both watches when there’s another room ahead. Start resets the board for free. Hold B until the bar fills to get a hint, which costs the bonus for that gate even if you reset it. The gate confirms two flashes and the next room shows the count. A normal flash refills on a call unless the room limits you to one per trip. The spare lasts until you use it or finish the room. In Second Watch, you can also quit at the gate and start the next stage with the spare after a reboot.

Finish a stage without hints or a catch to earn a wing. A catch rules out a new wing for that attempt. Pause and press A to retry the room. Wings you already earned are safe. Dark Tide opens after stage 2, Single Spark after stage 4 and Eclipse after stage 6. Watch for the countdown in the two trials without flashes. The shade wakes when it runs out. Earn all nine wings to reveal a special scene.

Press **Start** in a room to pause. Use **Left** and **Right** to read the controls, rescue tips and gate rules for your mode. **Start** resumes from any page. The main pause screen also lets you retry with **A** or return to the title with **B**. On a lamp board, **Start** resets the lamps instead.

Press **Start**, then **Select** on the main pause screen to turn music on or off. Calls and warnings still play. The setting lasts until you power off. The drums follow the shade and go quiet when you stun it. At a gate, the chimes rise as you light more lamps.

The 4 MiB build uses MBC5 with 8 KiB of battery RAM. Two copies of the record hold Second Watch progress, trial clears, wings, the next stage’s bonus and your Night Watch high score. On the next boot, press Up at the title to pick up at the latest unlocked stage. The game doesn’t save your position mid-room.

## Build both watches

Use Python 3.12 with the [Horizon requirements](../requirements.txt), [GBDK 4.6](https://github.com/gbdk-2020/gbdk-2020/releases/tag/4.6.0) and a C++17 compiler. Run this from Horizon with a fresh output folder.

    python3 panorama/afterglow.py LastLight --gbdk /path/to/gbdk

Open **LastLight/Mothlight.gbc**. Press A for Night Watch. Bring 18 moths home across six rooms. You can make several trips to each arch. One moth earns a point, two together earn three and three together earn six. A perfect run earns 36. Your high score saves when you choose an ending. Press B at the title for Quiet Trail, which keeps all six rooms and puzzles and lets you explore without the shade.

Ember Turn, Glass Wing and Last Light each end with a lamp puzzle. Pick a lamp with the D-pad. A flips that lamp and its neighbors above, below, left and right. Light them all. Only the last gate limits you to seven moves. Start resets the lamps and keeps your rescues. Hold B for a hint about which switch you need. If you’ve run out of room for a solution, the hint first resets that board.

At the last gate, give the choice a moment to appear, then press A to free the moths or B to seal the shade inside. There are three endings. To see dawn, earn at least 30 in Night Watch, skip hints on all three boards and free the moths. Start resets the lamps for free, but it won’t undo a hint. The gate warns you before you use one and shows when the First Sun ending is locked for the run.

Edit the score in [nocturne.py](nocturne.py). Each row holds eight melody notes and eight bass notes. A dot lets a note fade. Lowercase notes play softly and an exclamation point marks an accent. The [player](nocturne.c) uses pulse 2 for the melody, the wave channel for bass and noise for percussion. The builder fits the whole score and player into the unused end of one panorama index bank.

You can edit all six layouts in [afterglow.json](afterglow.json).

## How six rooms fit in 4 MiB

The six-room build keeps 1,755 places to stand. Walk along the side of a narrow hall and you'll see the same wall as someone standing in the center. That brings the total down to 587 camera positions. The game still checks your exact position when you move or pick up a moth.

[Afterglow](afterglow.py) sets a tile budget for each of three horizontal bands in each room. The [tile fitter](tilefit.cpp) gives similar patterns a shared drawing. A pattern gets the same replacement every time it appears in that band, which helps keep walls steady as you turn. The [builder](build.py) fits the extra campaign code and reward scenes into unused space at the ends of graphics banks. The music and its player share a bank with the panorama index.

All 256 banks are in use. If you change the layouts, check the room budgets in afterglow.py and the bank counts in manifest.json. The three-room builder packs the original tiles losslessly. It skips the six-room camera sharing and tile fitting. The island and flight tools have their own renderers.

## Original three-room edition

[One layout file](lanterns.json) takes you through First Light, Tide Cross and Dawn Walk. Each arch leads to the next room. The background is a full circle at each step. You can walk and turn at the same time.

### Make a cartridge

Run from Horizon with the Python dependencies installed and GBDK 4.6. Use a fresh output folder. If GBDK already points to the SDK, you can leave off the last two arguments.

    python3 panorama/build.py panorama/lanterns.json Halls --gbdk /path/to/gbdk

Open **Halls/Mothlight.gbc**. Press A to play Night Watch. Turn with Left and Right, hold B while turning for fine aim and walk with Up or Down. Select toggles the map pins. Tap A when the brackets turn green to call a moth. The shade starts hunting as soon as you carry one.

**Bank your moths at the glowing arch.** Bring one for a point, two for three points or three for six. The shade speeds up as you gather more. Tap B without turning to freeze it for three seconds. Each call refills one flash. A catch sends the moths still in your bag back to their perches. The ones you banked stay safe.

Rescue all three in each room. Press A after clearing a room to move on. A perfect run scores 18. Press Start to pause. From pause, A restarts the current room and B takes you to the title. Your best score lasts until reset.

For **Quiet Trail**, press B at the title, then A. You can take your time with these four moths. Look down the side passage in Tide Cross and try both branches of Dawn Walk in either order.

## Draw another room

Copy the JSON, then change a floor or reorder the rooms. Each room needs a name up to 14 characters long, a light setting and nine rows of nine characters. Use capital letters, digits and spaces for the name. The light can be `dusk`, `tide` or `dawn`.

| Mark | Meaning |
| --- | --- |
| `#` | Wall |
| `W L V R` | Special wall surfaces from the campaign |
| `.` | Open path |
| `^ > v <` | One starting point facing north, east, south or west |
| `1 2 3` | Place each moth once. The trail can use any subset. |
| `O` | Exit arch |

Use up to 32 connected floor squares with a solid wall around them. Place the exit next to a wall. At a corner, both straight approaches lead to the same refuge. Use the optional `"trail": [1, 3]` field to choose which moths appear on Quiet Trail. Leave it out for moth 1 alone. Start the first room facing a moth to teach the call. In later rooms give the player a reason to look around. Leave an open sight line to each moth. Check both routes in the emulator. A sleeping moth blocks movement near its center, and only two actors can be drawn at once.

## How the rooms fit

[The renderer](draw.py) samples the existing [campaign lens](../depths/lens.py) at steps of one seventh of a floor tile. It draws 640 columns around each position and clips the moths against the foreground. The renderer draws the arch on the end wall with the sill at floor level. The [packer](pack.py) shares identical tiles across all positions within each four-row band of a room. Each tile has a 16-bit index. A room change switches all three dictionaries, the minimap, actors, palette, position and starting direction together.

The example uses 491 of 512 banks, including bank zero for the reader. First Light takes 248 banks, Tide Cross 117 and Dawn Walk 125. Each 512-byte palette record stores two tile palette indices per byte. The last 128 bytes of each tile index record hold the shade’s bearing, range and next step for each possible location. The builder assigns whole rooms to either half of the MBC5 address space. The inner loop can then switch tiles by changing only the low bank byte. The full-screen panel and the scene use separate VRAM areas.

A room can use up to 65,536 distinct patterns per band and 255 actor images including the blank. The list can contain up to nine rooms if they fit. The builder stops when a room or the cartridge exceeds its limit. It decodes every packed panorama and compares it with the original before writing the ROM. Check **manifest.json** for counts, offsets and the cartridge hash. The intermediate files stay in the output folder.
