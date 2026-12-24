# Give an agent the controller

The browser works on its own. For a coding agent, start with the [Turntable skill](../skills/turntable/SKILL.md). For a client that supports local MCP tools, the connector also sends back actual screenshots and a record of the buttons it pressed.

## Codex plugin

Choose one installation method. If you've already used Mac Setup or configured the connector by hand, leave that copy in place.

For the Codex CLI with [uv](https://docs.astral.sh/uv/) available, unzip **Turntable-Codex-v1.7.zip** somewhere permanent. Open the extracted folder in Codex and paste the request in **Start Here.txt**. Or run both commands from that folder.

```sh
codex plugin marketplace add .
codex plugin add turntable@turntable-kit
```

Restart Codex. In a new chat, ask Turntable to build the lighthouse example and show the opening and ending. The plugin uses the bundled wheel, downloads Python 3.12 if needed and installs the dependencies into uv's cache. Finished games go in `~/Turntable Games`. The first launch needs network access. See [OpenAI's plugin packaging guide](https://developers.openai.com/plugins/build/plugins) for local marketplace details.

To remove just this installation, run `codex plugin remove turntable@turntable-kit` followed by `codex plugin marketplace remove turntable-kit`. Your games stay in place.

If you're working from the source checkout, `codex/` contains the packaging templates. Build the complete catalog with `python tools/plugin.py path/to/turntable_gbc-1.7.0-py3-none-any.whl out-plugin`. The release script also makes this archive. To exercise a fresh local Codex profile on macOS, run `python tests/codex_camera.py --plugin out-plugin/*.zip plugin-check`. That check starts an ephemeral thread and calls tools directly without sending a turn to a model.

## Codex on a Mac

On Apple silicon with macOS 14 or newer, open the separate **Turntable Setup** app and click **Install**. Restart Codex and try the prompt below. The app installs the skill and connector together. See [installation and removal](install-mac.md).

> Use $turntable and the lighthouse example to make a new island. Open with a wide orbit, move in on a landmark, then settle on the player. Let me fly after one pickup. Build the game and show me the camera test and ending.

## Manual setup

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

## Camera controls in a chat

Ask for `create_world(template="lighthouse")`. In `edit_world`, pass the following as `settings` to change the whole opening. Setting `cinema` to null in this tool removes the camera package. For standalone JSON, omit that property entirely.

```json
{"camera":"perspective","cinema":{"orbit":true,"zoom":true,"flight":1,"shots":[{"x":7,"z":7,"lens":2,"frames":145},{"x":3,"z":2,"lens":1,"frames":72}]}}
```

To add a time trial, pass `{"seconds":45,"auto_walk":false}` as `settings` in `edit_world`. Set seconds to null in that tool to remove the clock. A timed `press_buttons` result includes `seconds_left`. Scene `timeout` means the player missed the deadline.

After a verified `build_rom`, inspect the camera image and the checkpoints listed under `test`. Try `press_buttons` with `checkpoint="flight"` and `actions=["b up","b right","a"]` when that checkpoint exists. The result includes `lens`, `flying` and `shot_tick`. From the title, `["start","a"]` skips a scripted opening. Get [the full camera format](engine.md#camera-moves) for bounds and timing.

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

## Pick a starting shape

Pass a seed and a layout to `create_world`. The default `river` has two crossings. Try `crater` for a lake with a high rim, or `causeways` for four hills joined by bridges. These last two include a glider after the first pickup. You can edit the returned map the same way as any other world.

## Connect islands

Start with two to four world objects. Pass them in play order to `build_journey` as `worlds`. The connector tests each map, then drives the same buttons through the joined cartridge. It returns an arrival image per map, the path to a full replay GIF, the paths to the normalized maps and the combined ROM and report. Check the chapter names and inspect the pictures before delivery.

For branches and checkpoint controls, use `build_rom` on the single world you want to explore. Each journey build has a new output folder. A journey lasts until the player finishes the last island or switches off the cartridge.
