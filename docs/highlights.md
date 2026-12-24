# Choose the action in a 15-second clip

Run `python3 make.py demo castle` in the kit folder. Use the numbered folder it prints in place of `Games/CLOCKWORK CASTLE 01` below. Pick fresh output names each time.

```sh
python3 make.py clips "Games/CLOCKWORK CASTLE 01" -o trailer
```

Turntable replays the cartridge and uses the moments in `test/result.json` to show the opening, plate puzzle, ground combat, air battle and ending when available. Older chapter logs use button timing to estimate the action. Check the selected frame ranges in `trailer/clips.json`.

To pick the cuts yourself, repeat `--cut FIRST LAST` in playback order. Count from frame 1 and include both endpoints. Start at frame 121 or later. Keep the combined length within 896 frames. This example spends most of the time on the boss fight.

```sh
python3 make.py clips "Games/CLOCKWORK CASTLE 01" --layout portrait --cut 121 260 --cut 868 1022 --cut 3112 3562 --cut 4152 4301 -o boss
```

The three layouts use the same cuts and game audio. Short edits repeat to fill 15 seconds. For a native-aspect clip that stops after your last cut, use `movie` with the same ranges and an MP4 output name. Use `movie --full` without cuts to keep the entire run after boot.
