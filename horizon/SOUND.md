# Give a game its own sound

Start with a question. What should I recognize with my eyes closed?

In Highwater, the player hears a short rising call when they find a key. You hear it again at the end of the island. The night ferry slows that idea down. In Wakebreak a pair of quick notes says you cleared a gate. A lower pair means you missed. Those sounds need to be easy to tell apart while you’re steering.

## Try it

Open **Water Race.html**. Choose a course, pick a soundtrack and press **Listen**. Try **Gate**, **Miss** and **Finish**. Under **Write a melody**, enter a short phrase and press Tab. Save the JSON to keep your changes, then download the cartridge. The browser previews the notes. The cartridge plays them through the Game Boy’s four sound channels.

For an island, edit the `music` field in a numbered map. You can listen to the day and night versions of the first island by building the example.

    python3 start.py build

Open **Listen.html** in the run folder. Pick a mission, click a point on the waveform or jump to an event. These recordings come from the game playing in PyBoy. Keep the audio folder next to the page.

## Follow a tune through a game

A new island game and a seeded race start with a three-note call. The melody plays it first. A pickup answers an octave higher. The finish brings the phrase home. The generator chooses from twelve shapes and fits the notes to the key and pace of each area.

    python3 start.py new "Blue Bay" --title "BLUE BAY" --seed 855 --count 2
    python3 start.py race "Rapid Bay" --seed 74

Look for the notes in the numbered maps or in courses.json. Run the same command with the same seed and title in a fresh folder to get the same score. When you expand a campaign, the generator recognizes the opening Harbor pickup and carries that shape to new islands. It leaves existing files alone. If you replace the opening cue, write parts for the new islands too.

## Write a score

The same `music` field works in day, night and sky maps and on each course in courses.json. Start with a name or use an object to change individual parts.

```json
{
  "music": {
    "theme": "harbor",
    "frames": 17,
    "notes": "D4 - A4 B4 - F#4 E4 - G4 B4 - A4 - D4 - -",
    "cues": {
      "pickup": "D5 A5 B5",
      "clear": "D4 A4 B4 D5",
      "hurt": "A3 F3 D3"
    }
  }
}
```

| Field | What it changes |
| --- | --- |
| theme | Choose a backing from the list below. Leave it on `auto` for the map or course default. |
| frames | Frames per eighth note, from 8 to 28. Smaller numbers play faster. At 15 you get about 120 BPM. |
| notes | A loop of 8, 16, 32 or 64 notes. Use C3 through B6, sharps and spaces. A dash leaves room for the previous note to fade. |
| transpose | Shift the built-in parts by −5 to 5 semitones. Notes you write stay at the pitches you enter. |
| cues | Give pickup, clear or hurt a phrase of one to four notes. A race uses these for gates, the finish and mistakes. |
| sfx | Set to `false` for music alone. |

Use `"music": "effects"` to hear the cues on their own. Use `"music": "off"` for silence. A map from the first Horizon preview can contain an explicit `off`. Change it to `auto` or give it a score. A sky map inherits a day map’s silence or effects-only setting unless it supplies its own music.

| Theme | Key | Starting point |
| --- | --- | --- |
| harbor | D major | A walk along the water |
| orchard | F major | A light puzzle |
| crystal | E Dorian | High ledges and long gaps |
| lantern | C♯ minor | Slower exploration |
| cinder | C minor | A fight |
| thermals | E♭ major | Flying |
| regatta | D major | A busy sunny course |
| drift | E♭ Dorian | A slippery bend |
| undertow | C♯ minor | A fast night course |

The first pulse channel plays short answers and gives way to game cues. The second carries the melody. The wave channel plays bass. Noise supplies percussion, footsteps and spray. A built-in backing runs for eight bars. Each score takes 128 bytes.

Try holding A in a race. The music speeds up as you accelerate. On an island, fly, take the tram, enter a duel and try the free camera. Pause stops the sound. Looking around brings the music back at a slower pace. Switching the lighting leaves your soundtrack alone.

## Check the result

An ordinary verified build writes **audio.json**, **Listen.html** and WAV recordings. The log lists the cues the controller route triggered. Listen for the first pickup, a transition, a busy stretch and the ending. A cue in the log tells you when the game asked for it. Your ears tell you whether it came through. Try losing as well. The winning route can miss the warning you most need to hear.

To hear what happens when you make a mistake, keep the verified run together and pass its ROM to the mix check.

    python3 start.py mix "path/to/game.gbc"

Open the new **Listen.html** under **mixes**. Switch between **Game mix**, **Music** and **Effects** at the same point. Click **Repeat the selected cue** and choose an event. Click the waveform to leave the loop. **Show the music settings** gives you the field to edit in your project.

**Review close pairs of cues** lists events less than a quarter second apart across the whole game. Pick a pair, then repeat it and switch to Effects. In Highwater the first key and takeoff are seven frames apart. The wind uses noise so the last note of the key can finish. You decide whether both sounds come through.

The mix check replays the same buttons three times with different parts enabled in memory. It compares the full recording to the one from the build and flags changes in scene or level timing. These are separate performances. A muted cue can leave space for an answering note. Parts you switched off in the project stay off in all three takes.

**Hear a mistake and the retry** takes you to a separate run. A driver pauses, misses every gate and tries again. On an island with a boss, the controller lets the first duel run out of time, loses three hearts and retries. Listen for a pair of high notes while you can still shoot. A campaign without a duel skips that take.

For Wakebreak, save courses.json in a project folder and run `python3 start.py race-build "My Race/courses.json"` to test it. A direct browser download skips the emulator check. A routes-only check doesn’t record sound either.

`python3 start.py reel "path/to/game.gbc" -o play.mp4` records 15 seconds with the game’s audio. You’ll need FFmpeg for MP4. GIFs are silent.

Changing the music preserves the island campaign identifier. Some emulators pick a save by filename, and a new build has a new filename. Keep a backup of the original save before assigning a copy to the new ROM.
