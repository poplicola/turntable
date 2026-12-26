# Turntable Companion

This is an optional local MCP server. If your AI tool can read files and run commands, you can just open Horizon and point it at [SKILL.md](SKILL.md).

Use Companion when you want the assistant to get pictures from the emulator, try a move and replay the same moment with a different input. It makes original projects in **Turntable Games/Horizon** under your home folder. It doesn't install itself in your AI app, open a network listener, publish or flash hardware.

## Start with a separate environment

Run these commands in the folder containing companion.py with Python 3.12.

    python3 -m venv .companion
    .companion/bin/python -m pip install -r requirements.txt "mcp>=1.12,<2"

On Windows, use `py -3.12` for the first command and `.companion\Scripts\python.exe` for the second.

Add a local **stdio** server in your AI client. Use the absolute path to that environment's Python as the command. Its first argument is the absolute path to **companion.py**. Pass `--workspace` and the absolute path to a folder of your choice as two more arguments to keep the projects elsewhere. Allow time for a game to build and play through on the first call.

## Try this prompt

> Use Turntable Companion to make three flying courses. Play to frame 440 on the guide, show me the pictures and try 45 frames of boost and a left turn from there. Save that attempt. Show me the HTML replay and tell me which ring I should watch.

| Tool | What you get |
| --- | --- |
| example_game | A fresh, editable copy of one Field Kit game, such as Far Vale or Mothlight. No ZIP is needed. |
| make_game | A new game ID, source names, ROM, verification route length, design review and playable page |
| read_game | One editable JSON document by its listed name |
| edit_game | A fresh build from complete replacement documents. The original stays put. |
| play_game | Six emulator pictures and the last frame number. With save enabled it also writes the run, pictures and a playable HTML file. |
| blind_games | A randomized comparison folder for two different versions of the same kind of game |

For **play_game**, use `guide`, `opening` for a fly-in when listed, `alternate` on a branching quest, `boot` or a saved take ID. Set the frame to stop at, then append button presses. For example, `[{"buttons":"a left","frames":45},{"buttons":"","frames":20}]` holds A and Left together, then releases both. Each call replays from boot. The game and take IDs last for the server session. Projects and exported replays stay on disk.

Keep private details out of the premise. Projects save it as typed. Send only the **judge** folder to a fresh reviewer if you want an independent comparison.


## Start from Far Vale

> Use example_game to make a copy of Far Vale. Inspect the opening with play_game, then look at frame 360 on the guide route to see the glider. Change the color of the bridge approaches and give me both versions of that frame. Keep my original copy.
