# Skyway

Fly a low bank, a vertical loop, a dive and a roll in [Sunspire](sunspire.json). The camera follows a fixed course. You steer the plane in two axes. Keep a ring green as you pass through it to light it. The little hollow square points to the crossing. Eight of twelve gets you home.

## Change a shot

From the Horizon folder, run this with Python 3.12 and a C++17 compiler. Set CXX if your compiler has a different name.

    python3 start.py skyway skyway/sunspire.json --preview Sunspire

Open **Sunspire/preview.png**. Look at view 135, then change its last number from 29 to 45 in a copy of the JSON. Run the preview with your copy and a fresh output folder. You’ll see a steeper bank. This works without Wind Atlas or the Game Boy toolchain.

Each key holds the view number, yaw, pitch and bank in degrees. Start at view 0. The last key gives the duration in views, from 120 to 1,536. Each view lasts two Game Boy frames, about 30 views per second. Keep angles continuous. Sunspire’s pitch goes from 0 to 360 through the loop and stays near 360 afterward. Its roll ends at −360. The local axes stay continuous through vertical flight.

* **start** gives world X, height and Z. At zero angles you look along positive Z. Positive yaw turns right, positive pitch climbs and positive bank lowers the right wing.
* **speed** sets world units per view, from 0.25 to 2. **focal** sets the focal length in pixels, from 65 to 160. **seed** controls the coastline.
* **features** pairs a view number with a sign of up to seven capital letters. The first sign starts at zero.
* **gates** holds each crossing view, horizontal offset, vertical offset and maximum side drift. Use whole pixels relative to the plane’s resting center at (80, 89). Positive Y goes down. Keep at least 68 views between crossings. Horizontal distance plus drift can reach 54 pixels and vertical distance can reach 32.
* **goal** sets the number of rings to light. **name** is the course title.

## Build Wind Atlas

The cartridge adapter uses the separate Wind Atlas single-player checkpoint 04 project. It needs the original Wind-Atlas.gbc, source.json, engine/firmament sources, engine/runtime headers and GBDK 4.6. The public preview runs independently.

    python3 start.py skyway skyway/sunspire.json /path/to/atlas-cinema Flight --gbdk /path/to/gbdk

Open **Flight/Wind Atlas.gbc** in a Game Boy Color emulator. A or Start launches the course. Start pauses, then Start resumes or B returns to the menu. A retries after a flight. B on the title or results screen opens the campaign. The course keeps your best score until reset and leaves the campaign save alone.

## How the cartridge draws it

The compiler interpolates the camera keys, integrates the flight path and renders a 3D coast ahead of time. The cartridge streams the scene in two alternating VRAM banks. It moves the rings using their projected axes, steers the plane and checks each crossing live. Changing the course requires a rebuild.

Each views.bin begins with 64 palette bytes. Each 4 KiB view holds 176 patterns, two 576-byte maps and 128 bytes for projected objects and effects. The first 2 MiB of the ROM holds the campaign and reader. Sunspire uses an 8 MiB MBC5 cartridge with 8 KiB of battery RAM.

## Check Sunspire

Run these from Horizon after a fresh build. Use a Python environment with the Horizon requirements. The mGBA replay needs Node and writes raw video and audio once per output folder. The campaign check uses the original completed-save.ram and complete-inputs.json fixtures in the separate project.

    python3 skyway/check_path.py
    python3 skyway/playtest.py Flight
    python3 skyway/replay.py Flight
    node skyway/check.cjs Flight
    python3 skyway/check_frames.py Flight
    python3 skyway/check_campaign.py Flight /path/to/atlas-cinema
