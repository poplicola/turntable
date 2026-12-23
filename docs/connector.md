# Give an agent the controller

The browser works on its own. For a coding agent, start with the [Turntable skill](../skills/turntable/SKILL.md). For a client that supports local MCP tools, the connector also sends back actual screenshots and a record of the buttons it pressed.

## Set up once

From the folder containing pyproject.toml, use Python 3.11 or newer. On macOS or Linux, run the following in a terminal. If you've already made the virtual environment, skip the first line.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ".[mcp]"
turntable doctor
```

Keep this folder in place. Choose a workspace for the games. The example below uses a new folder in your home directory.

### Codex CLI

Check `codex mcp list` for an existing entry called turntable first. This command saves a local server configuration. Run it once, then start a new session.

```sh
codex mcp add turntable -- "$PWD/.venv/bin/turntable" serve --workspace "$HOME/Turntable Games"
codex mcp get turntable
```

If you'd like Codex to pick up the skill in a project, copy the entire `skills/turntable` folder into that project's `.agents/skills/` folder. Keep any existing skill you edited. You can also point the agent directly to SKILL.md. See the [Codex MCP guide](https://developers.openai.com/codex/mcp/) and [skill discovery guide](https://developers.openai.com/codex/skills/).

### Other local clients

Use the absolute path to the executable inside the environment. On Windows the executable is in .venv/Scripts/turntable.exe. For clients using an mcpServers object, replace both paths below with your own.

```json
{
  "mcpServers": {
    "turntable": {
      "command": "/absolute/path/to/.venv/bin/turntable",
      "args": ["serve", "--workspace", "/absolute/path/to/your/games"]
    }
  }
}
```

The client launches the process over standard input and output. There is no listening port. A browser-only chat without a local MCP client can still use **Copy AI prompt**. Your chat provider may receive the maps, images and local paths returned to the client. The server doesn't flash cartridges or publish files.

## First request

> Use Turntable to make a frost island called BELL AT DUSK. Hide five keys along a climb to a tower. Reveal them one at a time. Disable automatic walking. Show me the first draft, then play the actual ROM. Check that holding A leaves the player still. Turn right and left from the same position. Fix a problem you see and show me both versions. Give me the winning ROM, map and proof.

## What the agent can do

| Tool | What comes back |
| --- | --- |
| describe_kit | Installed runtime, workspace, map symbols and limits |
| create_world | A complete world object from a template or numeric seed |
| edit_world | A new validated world after a batch of edits |
| check_world | Reachable squares, item count, shortest route length and size |
| preview_world | Four terrain views, an editor and world JSON |
| build_rom | A cartridge, report, editor and emulator evidence by default |
| press_buttons | The latest screen sequence, player position, camera angle and a branch id |
| test_rom | A fresh playthrough and contact sheet |
| compare_builds | A comparison image and measurements for two versions |

Pass the world object between calls. Only the server chooses output filenames. IDs last for one server session. Keep the JSON to use the map again after a restart. Start a new build from that JSON if an id expires.

For a hands-on test, pass a build id and `["start","b right"]` as the actions to press_buttons. Pass the returned play id as from_id with `["up"]`. Use the same from_id again with `["down"]` to try the other direction. Each branch replays controller input from boot. There's no memory editing.

Use `{"buttons":"a","frames":180,"release":18}` for a hold. A tap defaults to three frames followed by 18 released frames (48 after a B combination). The last six screens appear in reading order. A branch allows up to 128 actions and 7,200 frames including earlier actions. The folder includes screen.png, recent.png, states.json, actions.json and buttons.json.

If the tools don't appear, check the executable path and run the environment's `turntable doctor`. If MCP is missing, install the extra in that same environment. A missing optional GBDK compiler is fine when the bundled runtime is ready.

## Play from a checkpoint

Build with verification and look at `test.checkpoints`. Give `press_buttons` the build id, `checkpoint="receiver"` and `actions=[]` to inspect the radio. Use `from_id` with that play id and `actions=["a"]` to lock the current heading. Try another branch from the same play id with `actions=["b right","a"]`. You can inspect the resulting screen and compare `tuning_letter` on each branch.

Each checkpoint replays the verified controller recording from power-on. The emulator checks the game, position, camera and pickups before it applies your inputs. A bridge checkpoint is the moment before the crossing on the tested route. The numbers count visits, so the same bridge can appear more than once.

The CLI also accepts checkpoints. Use a fresh folder for each output.

```sh
turntable build examples/last-orbit.json -o orbit --verify
turntable pad orbit '[]' --checkpoint bridge-2 -o crossing
turntable pad orbit '["a"]' --checkpoint receiver -o radio
```

### Test the instructions a player sees

Call `test_rom` with a build id and `guide_turns=1`. After the usual test a second player presses Start, turns right once and follows the visible text using the D-pad, Select, A and B. It sees only the emulator picture. The result includes `guide.inputs` and `guide.final`. Open `lcd/guide.json` in the test folder to review its moves. Try 0 through 3 starting turns, or leave the argument out to skip this extra run.
