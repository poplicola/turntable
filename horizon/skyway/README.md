# Skyway

[Sunspire](sunspire.json) starts in Flight School. Press **A** for the selected lesson. The plane waits for you at the stunt sign. **Press B once** to fly the maneuver. If you press B early, the green GO sign confirms the next trick. Another tap won’t cancel it.

Keep steering as the coast turns. Left stays left even upside down. Aim for the gold square and let go when it turns green. Gold earns one light. The smaller blue target earns two. A stunt moves the gold target and adds one light to a hit or takes one away on a miss.

| Flight | Lights to pass | Perfect | Unlock |
| --- | ---: | ---: | --- |
| First Loop | 2 | 4 | Swift |
| Reef Dive | 4 | 7 | Manta |
| Sky Roll | 5 | 7 | Sunbird |
| Grand Tour | 12 | 20 | Aurora |

**A** on a clear takes you to the next level. **Start** retries. **B** returns to level select. At the title use Left and Right for levels, Up and Down for planes. Swift and Sunbird accelerate to three pixels per view. Manta and Aurora reverse direction immediately. Finch cruises at two pixels per view.

**Start** at the title launches Quick Flight, the whole course with an eight-light goal and fast steering. In Quick Flight and the Grand Tour, tap A at the stunt sign to glide instead. Hold A in flight for the gold aim arrow. **AUTO** warns you about a bank.

## Change a shot

From the Horizon folder, run this with Python 3.12 and a C++17 compiler. Set CXX if your compiler has a different name.

    python3 start.py skyway skyway/sunspire.json --preview Sunspire

Open **Sunspire/preview.png**. Look at view 135, then change its last number from 29 to 45 in a copy of the JSON. Run the preview with your copy and a fresh output folder. You’ll see a steeper bank. This works without Wind Atlas or the Game Boy toolchain.

Each key holds the view number, yaw, pitch and bank in degrees. Start at view 0. The last key gives the duration in views. Each view lasts two Game Boy frames, about 30 views per second. Sunspire lasts 1,080 views and stores 444 more for the three optional paths. Keep the total at or below 1,536 views.

* **start** gives world X, height and Z. At zero angles you look along positive Z. Positive yaw turns right, positive pitch climbs and positive bank lowers the right wing.
* **speed** sets world units per view, from 0.25 to 2. **focal** sets the focal length in pixels, from 65 to 160. **seed** controls the coastline.
* **features** pairs a view number with a sign of up to seven capital letters. The first sign starts at zero.
* **maneuvers** names turns and sets the countdown for each. Use the first view, last view and a four-letter name. Flight School shows the next stunt during the last three seconds of the approach, even during a bank.
* **choices** adds optional flight paths. In `[266,418,"LOOP",4,-39,-23]`, the loop starts at view 266, rejoins the route at view 418 and moves the fourth gold target 39 pixels left and 23 up from center. Match the first three fields to a maneuver. Choose LOOP on a straight stretch, DIVE with room above the water or ROLL. Use even view numbers for both ends and the course duration. Allow at least 60 views before the crossing on the alternate path.
* **lessons** adds three training segments and a final over the whole course. Each entry gives the name, first view, exclusive end and goal. Use even boundaries and one complete stunt in each lesson. Keep the goal reachable on gold alone. Clear a lesson to record its best score and unlock the next one.
* **gates** holds each crossing view, horizontal offset, vertical offset and maximum side drift. Use whole pixels relative to the plane’s resting center at (80, 89). Positive Y goes down. Keep at least 68 views between crossings. Horizontal distance plus drift can reach 54 pixels and vertical distance can reach 32.
* **doubles** is optional. For instance, `[3, -49, -21]` adds a two-light target to the third crossing, 49 pixels left and 21 up. For each entry use a distinct crossing number starting at 1. Keep X within ±50 pixels, Y within ±28 and at least 36 pixels of horizontal separation from the gold target at the crossing. The blue target allows an error of 8 pixels across and 7 vertically. Gold allows 15 across and 13 vertically. Without doubles, AIM appears throughout the course.
* **goal** sets the number of lights to earn. Keep it reachable using gold alone. **name** is the course title.

## Keep still colors steady

Look at the waterline as the plane banks. A patch of water can flash even when the source drawing stays the same. The exporter has to redraw all 360 visible cells with just 176 patterns.

    python3 start.py skyway skyway/sunspire.json --scenery steady --preview SunspireSteady

Open **SunspireSteady/preview.png** alongside your first preview. Both use 4,096 bytes per view. The steady exporter tries flipping tiles horizontally and vertically. It rejects a candidate if it makes more pixels the wrong color or raises the total color error in that view. It then picks a sequence that balances color error against changes in pixels that should have stayed still.

**scenery.json** reports both versions of your course. Lower is better for all four measures.

| Field | What it counts |
| --- | --- |
| `wrong_pixels` | Pixels with a different RGB555 color from the drawing |
| `color_error` | Sum of squared differences in red, green and blue, weighted 2, 3 and 1 |
| `shore_error` | The same measure on both sides of an edge where land meets water |
| `still_changes` | Color changes at pixels whose source color stayed the same across two views |

On this course, the exporter changed 1,403 of 1,524 pages. Across the stored pages, color error fell 17.1%, shoreline error fell 24.5% and still changes fell 13.4%. The last measure follows storage order, which puts the three optional paths after the main route. See the [comparison](../experiments/README.md) for the earlier course.

The default is `--scenery classic`. It skips the second fit. The camera and ring data stay the same in either mode.

## Build Wind Atlas

[Download the Horizon kit](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Horizon.zip) and use its Wind-Atlas folder for the campaign data and replay files. If you're working from Git, copy Wind-Atlas into horizon. Use Python 3.12 with the [Horizon requirements](../requirements.txt), a C++17 compiler and GBDK 4.6. Run the command below from Horizon. You can also [build the two-player version](linked/README.md) with the same files.

    python3 skyway/build.py skyway/sunspire.json Wind-Atlas Flight --scenery steady --gbdk /path/to/gbdk

Open **Flight/Wind Atlas.gbc** in a Game Boy Color emulator. Start pauses a flight. Press Start again to resume or B to return to the menu. At the title, B opens the original Atlas campaign.

Flight School keeps two checked copies of its unlock count and four best scores in the last 64 bytes of cartridge RAM, at 0xBFC0 and 0xBFC8. Quick Flight keeps a session best. Neither writes the original campaign records.

## How the cartridge draws it

The compiler interpolates the camera keys, integrates the flight path and renders a 3D coast ahead of time. The cartridge streams the scene in two alternating VRAM banks. It moves the rings using their projected axes, steers the plane and checks each crossing live. Changing the course requires a rebuild.

Each views.bin begins with 64 palette bytes. Each 4 KiB view holds 176 patterns, two 576-byte maps and 128 bytes for projected objects and effects. The first 2 MiB of the ROM holds the campaign and reader. Sunspire uses an 8 MiB MBC5 cartridge with 8 KiB of battery RAM.

## Check Sunspire

Run these from Horizon after a fresh build. Use a Python environment with the Horizon requirements. The mGBA replay needs Node and writes raw video and audio once per output folder. The campaign check uses the original completed-save.ram and complete-inputs.json fixtures in Wind-Atlas.

    python3 skyway/check_path.py
    python3 skyway/check_steady.py
    python3 skyway/playtest.py Flight
    python3 skyway/replay.py Flight
    node skyway/check.cjs Flight
    python3 skyway/check_frames.py Flight
    python3 skyway/check_campaign.py Flight Wind-Atlas
