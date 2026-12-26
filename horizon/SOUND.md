# Give a game its own sound

Start with a question. What should I recognize with my eyes closed?

In Highwater, the player hears a short rising call when they find a key. You hear it again at the end of the island. The night ferry slows that idea down. In Wakebreak a pair of quick notes says you cleared a gate. A lower pair means you missed. Those sounds need to be easy to tell apart while you’re steering.

## Change the music and keep your map

Open **Sound studio** in the Field Kit. Pick the game you're working on and press **Play**. Change the lead or edit a cue. **Hear original** lets you compare. Click **Save music only**. The download holds the edited tracks. A JSON copy includes the level data too.

For example, edit Far Vale and put **Far-Vale.score.json** in your kit folder. Run this from that folder.

    python3 Horizon/start.py remix "Projects/Far Vale.zip" --score Far-Vale.score.json -o NewTune

Open **NewTune/Play.html**. To score a game you've already changed, use your own Project folder in place of the ZIP. Match the game type and stage order. Tracks follow the stage number, even when you rename a stage. Each edit replaces the full music setting for that stage, including its cues.

To start with your own sound, run the following in the Field Kit folder. Open **MySound/Sound.html**, edit the score and put **Turntable.score.json** in the kit folder.

    python3 Horizon/start.py sound Draft/Project -o MySound
    python3 Horizon/start.py remix Draft/Project --score Turntable.score.json -o MySecondTake

## Start with a browser save

In **Island Studio**, click **Save project**. Put the downloaded file in the Field Kit folder and name it **Islands.json**. Open a terminal in that folder.

    python3 Horizon/start.py sound Islands.json -o MyStudio

Open **MyStudio/Sound.html**, change the music or a pickup cue and choose **Save music only**. Put the score beside Islands.json. Build into a fresh folder and open **Rescored/Play.html**.

    python3 Horizon/start.py remix Islands.json --score Turntable.score.json -o Rescored

Open **Rescored/Island Studio.json** in Island Studio to keep working on the same islands. Changing the lead or drums keeps the new notes and cues. Choosing a different theme replaces the score.

## Write a tune before you build

Try the bundled islands first.

    python3 start.py sound

Open **Sound.html** at the path it prints. Pick **Day 1** and play the main theme. Click **New 8-note loop**. Pick a step in the first row, choose a pitch and press **Play**. You can fill in the rest while the bar repeats. The green outline marks the step you’re editing. The gold one shows what’s playing.

Change the lead or the drums. Under **Mix**, try the bass on its own. Check **Hear original** to compare your edit with the version you opened. For a longer melody, use **Expand to 64**. Now each row is a separate bar. **Undo** works one change at a time on the current track.

You can open your own project folder or a single JSON file.

    python3 start.py sound "Blue Bay"
    python3 start.py sound "Blue Bay/maps/night/2.json"
    python3 start.py sound "My Race/courses.json"
    python3 start.py sound "My Arcade/project.json"
    python3 start.py sound "My Flight/flightway.json" --record
    python3 start.py sound "My Dungeon/depths.json" --record

### Give the whole game a tune

Pick **Day 1** and click **Score the game**. Try E4, G4 and C#5 in Highwater. Click **Hear**. Each track puts your three notes in its own key. **Another idea** gives you a different opening. **Reset** goes back to the one you started with.

Pick a track title and press **Play** to hear how the tune fits. The brighter bars show where it comes back. **Vary this track** cycles through 15 arrangements. Try the title screen, a faster passage and the ending under **Preview**. Check **Hear current version** to compare. **Hear one bar per track** plays the checked tracks in order.

Try **Quick pair** if the gates come up fast. **Ripple** gives a pickup four notes. **Echo the tune** plays your three notes an octave up. To keep your own cues, choose **Keep current**. To change just the cues, uncheck **Write melody**. Each track keeps its backing, tempo and instruments.

Check the tracks you want to change. A track with a written melody or cue starts unchecked. **All music** includes those tracks too. Silent tracks and effects-only tracks stay as they are. If you switched effects off, they stay off.

Click **Apply**. You can still edit individual notes and cues. The group **Undo** button restores the tracks you just changed and skips any you’ve edited since.

### Keep your changes

**Save all maps** downloads a ZIP with the day, night and sky maps you opened. It includes the quest story if you have one. Unzip it into a fresh folder. Copy your original brief.json beside the new maps folder if you have one. Try the result with `python3 start.py build "My copy/maps"`.

**Save JSON copy** downloads just the current file. A race, flight, dungeon or arcade project keeps all its stages in one file. If you opened a single island map, put the new file in the same spot in a copy of the project.

Download your changes before closing the tab. The browser leaves your originals alone. The page contains the JSON files you opened, so share it only if you want to share those too.

### Score a flight or a dungeon

In Flightway, pick a route and listen to **Ring** and **Miss**. Can you tell them apart while you’re steering? In Mothlight, pick a night and compare **Moth** with **Blocked**. Try **Briar in sight** to hear the melody drop lower. **Arch open** plays after you’ve rescued the last moth.

Use **Score the game** to carry three notes across the routes or nights you check. To try a stage with just the built-in cues, choose **Effects only** under **Theme**. To keep the tune and mute the cues, uncheck **Play effects**. **Undo** restores the previous score.

Click **Save JSON copy**. In **Flight School** or **Lantern**, choose **Open JSON**, select the download and click **Download .gbc**. That loads the whole project, so save any edits you’ve made in that tab first.

For a controller test, pass the downloaded file to the matching build command. Use its actual name, even if your browser added a number.

    python3 start.py flightway-build "My copy/flightway (1).json"
    python3 start.py depths-build "My copy/depths (1).json"

### Put a tune in Pocket Worlds

Run `python3 start.py sound "My Arcade/project.json"` and open the **Sound.html** it creates. Try changing a stage’s lead or writing a new loop. Click **Save JSON copy**.

Open the matching **Boards.html** and choose **Load music**. Pick the JSON you just saved. That brings in the whole soundtrack and keeps the board edits you’ve made in this tab. **Open JSON** replaces both the boards and the music. Both options need the same games, stages and terrain in the same order.

Turn on sound and click **Play here**. Use **Undo** to get the old score back. When you’re happy, click **Download .gbc** to play the new mix on your handheld. **Save JSON** keeps your boards and score together for the next round.

### Hear the Game Boy driver

    python3 start.py sound "Blue Bay" --record -o "Sound check"

Choose a new output folder. With `--record`, PyBoy runs the score player by itself and saves short WAVs next to **Sound.html**. Try the opening, a faster passage, the win and the finale. Keep the track folders with the page. These takes capture the score you opened. The live editor approximates the chip as you make changes. To record your edits, save a copy and run the command on that version.

On a flight, try **Brake** under **Recorded in PyBoy**. In a dungeon, try **Footstep** and **Clear a briar**. The four lights follow the Game Boy’s sound register during playback. A channel can stay on as a note fades to silence.

For an island playthrough, run `python3 start.py build`. Keep the audio folder next to **Listen.html**. You can pick a mission, click the waveform or jump to an event.

### Try a race with just a browser

Open **Water Race.html**. Pick a course and press **Listen**. Try changing **Lead** from Pluck to Bell. Switch **Drums** to None. Can you still tell where the beat is?

Choose **Third pass** to hear the drums drop out for two bars. Try **Victory** and **Final course** to hear how they end. **Gate**, **Miss** and **Finish** play just the cues. Under **Write a melody**, enter a short phrase and press Tab.

Save the JSON to keep your changes, then download the cartridge. Listen on the Game Boy for the final balance.

## Follow a tune through a game

A new island game and a seeded race start with a three-note call. The melody plays it first. A pickup answers an octave higher. The finish brings the phrase home. The generator chooses from twelve shapes and fits the notes to the key and pace of each area.

    python3 start.py new "Blue Bay" --title "BLUE BAY" --seed 855 --count 2
    python3 start.py race "Rapid Bay" --seed 74

Look for the notes in the numbered maps or in courses.json. Run the same command with the same seed and title in a fresh folder to get the same score. When you expand a campaign, the generator recognizes the opening Harbor pickup and carries that shape to new islands. It leaves existing files alone. If you replace the opening cue, write parts for the new islands too.

## Write a score

Use `music` in a map, race course, flight route, dungeon night or arcade stage. Arcade stages inherit the game’s score if you leave it out. Start with a name or use an object to change individual parts.

```json
{
  "music": {
    "theme": "harbor",
    "frames": 17,
    "tone": "flute",
    "groove": "lilt",
    "variation": true,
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
| theme | Choose a backing or leave it on `auto` for the stage default. |
| frames | Frames per eighth note, from 8 to 28. Smaller numbers play faster. At 15 you get about 120 BPM. |
| tone | Pick a lead and matching bass sound. Try `flute`, `pluck`, `bell` or `reed`. |
| groove | Pick a drum pattern. Try `lilt`, `march`, `skip`, `pulse` or `none`. |
| variation | Defaults to `true`. Set to `false` to repeat the same eight bars. |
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

Pulse 1 plays short answers and gives way to game cues. Pulse 2 carries the melody. The wave channel plays bass. Noise supplies percussion, footsteps and spray. A built-in backing runs for eight bars. Each score takes 128 bytes.

## Hear what changes

Leave an island running for a minute or two. On the second pass you’ll hear a higher answer. The third leaves two bars open for echoes. On the fourth the bass jumps up an octave in places and you get a drum fill. Then it starts over.

The island title borrows the first three notes it finds in the first bar. You’ll hear them again if you let the last victory play out. A race starts right on the beat and ends with a quicker finish. You can move on at any point.

Hold A in a race. The music picks up speed over a few beats without going back to the top. On an island, fly, take the tram, enter a duel and try the free camera. Pause stops the sound. Looking around brings the music back at a slower pace. Switching the lighting leaves your soundtrack alone.

## Check the result

A verified island, race, flight or dungeon build writes **audio.json**, **Listen.html** and WAV recordings. The log lists the cues the controller route triggered. Listen for the first pickup, a transition, a busy stretch and the ending. A cue in the log tells you when the game asked for it. Your ears tell you whether it came through. Try losing as well. The winning route can miss the warning you most need to hear.

Pocket Worlds saves the whole playthrough in **audio.wav**. To listen stage by stage, keep the build folder together and run the same mix check you’d use for an island or a race. Give it the path to your cartridge.

    python3 start.py mix "path/to/game.gbc"

Open the new **Listen.html** under **mixes**. Switch between **Game mix**, **Music** and **Effects** at the same point. Click **Repeat the selected cue** and choose an event. Click the waveform to leave the loop. **Show the music settings** gives you the field to edit in your project.

Flightway and Mothlight compare every displayed frame of the three takes. If you left effects on, there’s an extra recording. In Flightway the pilot misses every ring, retries and clears the first one. In Mothlight you’ll hear a blocked step, a pause and a restart. The four channel lights follow the take you select.

Each arcade clip starts when you take control and ends when the replay leaves the win screen. For the whole ending, try `python3 start.py sound project.json --record`. In an arcade mix, the extra recording plays a blocked putt or move, restarts the stage and tries a legal move. Listen for silence during the pause. You’ll see this option when a stage has a blocked opening move and effects are on.

Each take is a WAV in the **audio** folder. **Open WAV** opens the selected file in a separate tab. If you’re serving the page over HTTP, **Save WAV** downloads it.

**Review close pairs of cues** lists events less than a quarter second apart across the whole game. Pick a pair, then repeat it and switch to Effects. In Highwater the first key and takeoff are seven frames apart. The wind uses noise so the last note of the key can finish. You decide whether both sounds come through.

The mix check replays the same buttons three times with different parts enabled in memory. It compares the full recording to the one from the build and flags changes in scene or level timing. These are separate performances. A muted cue can leave space for an answering note. Parts you switched off in the project stay off in all three takes.

**Hear a mistake and the retry** takes you to a separate run. A driver pauses, misses every gate and tries again. On an island with a boss, the controller lets the first duel run out of time, loses three hearts and retries. Listen for a pair of high notes while you can still shoot. A campaign without a duel skips that take.

For Wakebreak, save courses.json in a project folder and run `python3 start.py race-build "My Race/courses.json"` to test it. A direct browser download skips the emulator check. A routes-only check doesn’t record sound either.

`python3 start.py reel "path/to/game.gbc" -o play.mp4` records 15 seconds with the game’s audio. You’ll need FFmpeg for MP4. GIFs are silent.

Changing the music preserves the island campaign identifier. Some emulators pick a save by filename, and a new build has a new filename. Keep a backup of the original save before assigning a copy to the new ROM.
