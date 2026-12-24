# Give an island its own tune

Open **Map editor → Music**. Choose a soundtrack and click **Listen** to preview one loop. Click **Stop** or press **Esc** to cut it short. Click **Build & preview**, then **Download ROM** to keep the tune in your game. The editor approximates the chip. Open the .gbc file in an emulator or on a Game Boy Color to hear the cartridge mix.

Older maps keep their original music. Orbit worlds use Orbit. All other themes use Coast. Choose **Effects only** to hear pickups and other cues on their own.

## Write a melody

Choose **Custom melody**. The first two bars of the selected song appear in the editor. Try changing the last note. A dash lets the previous note ring out. The editor accepts 8, 16, 32 or 64 space-separated steps and repeats the phrase over eight bars. Use the natural notes from C4 through B5, plus E3, B3, F#4 and F#5.

A coding agent can set the same options in world.json. Add a `music` field using a preset name, such as `"music": "dusk"`. Or try this eight-step melody.

```json
{
  "music": {
    "backing": "chase",
    "notes": ["A4", "C5", "E5", "-", "A5", "E5", "C5", "-"]
  }
}
```

| Preset | Four bars of chords | Approximate tempo |
| --- | --- | --- |
| `coast` | Em, C, G, D | 149 BPM |
| `orbit` | Same backing as Coast, different melody | 149 BPM |
| `chase` | Am, F, Dm, G | 179 BPM |
| `lighthouse` | Em7, C, G/B, D/A | 128 BPM |
| `dusk` | G, D, Em, C | 112 BPM |
| `off` | Effects only | — |

Omit `backing` to use Coast. Omit the entire `music` field to follow the theme again. With the MCP connector, pass `music=null` in `edit_world` to remove your override.

The 105-byte score lives in the fixed ROM bank. It contains an eight-byte signature, the number of display frames per step, 64 melody steps and 16 bass periods. Camera transfers leave the score available, and timing follows the display clock through turns, flight and dialogue.
