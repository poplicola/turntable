# Make your first game in Codex

Turntable Setup is a local preview for **Apple silicon Macs running macOS 14 or later**. You'll need Codex on the Mac. The app brings its own Python, emulator and game tools. You can run Setup offline and you won't need Terminal or an administrator password.

Check the signature and notarization status for your specific build. Local builds skip notarization by default. macOS may block a downloaded copy. If that happens, use the browser editor in the source kit or follow the manual setup in `docs/connector.md`.

## Start with a lighthouse

1. Unzip the Mac build and double-click **Turntable Setup**.
2. Click **Install**. Setup checks that the game tools can answer a request.
3. Click **Copy prompt**. Quit and reopen Codex, start a fresh chat and paste the prompt.

> Use $turntable to make a Game Boy Color adventure about a dark lighthouse. Start with a slow orbit, zoom in, then let me glide to the tower. Build the ROM and test the ending.

Open **Turntable Games** in your home folder to see your projects. Keep the editable world file alongside the playable `.gbc` file. You can move the Setup app after installation.

## What changes on your Mac

- The [Codex skill](https://developers.openai.com/codex/skills/) goes in `~/.agents/skills/turntable`.
- The game tools and install record go in `~/Library/Application Support/Turntable/Codex`.
- Setup adds a local [MCP server](https://developers.openai.com/codex/mcp) named `turntable` to `~/.codex/config.toml`. If Setup sees a custom `CODEX_HOME`, it uses that profile instead. Before changing an existing config, it saves a copy in `turntable-backups` beside the file. Keep those backups private.
- The game tools run on this Mac. Your normal Codex settings still apply to chats and tool results. Setup doesn't sign you in or flash a cartridge.

## Update or remove

Open the latest Setup and choose **Install again** to update. To uninstall, choose **Remove** and confirm. Restart Codex after either change. Your games and settings backups stay in place.

If you've already added a Turntable server by hand, Setup will leave it alone. Keep that setup or back it up and remove the old entry in Codex first. If you've edited the skill or runtime, move your copy somewhere safe before trying again. A changed server entry needs review in the config file. Setup won't overwrite it.

## Package and test a local build

On the build Mac you'll need Xcode, Python 3.12, uv, the Turntable wheel and an internet connection. For the discovery test you'll also need the Codex CLI. From the project root, give each command a fresh output directory.

```sh
python3.12 installer/build.py dist/turntable_gbc-1.4.0-py3-none-any.whl ../Turntable-Mac
python3.12 tests/install_mac.py ../Turntable-Mac/*.zip ../Turntable-Check
python3.12 tests/codex_camera.py ../Turntable-Signed/*.zip ../Turntable-Codex-Check
```

Add `--upgrade-from /path/to/older.zip` to the second command to test an upgrade. The check uses a separate home and Codex profile. It tests the packaged helper, asks the Codex app server to list the skill and tools, builds and plays Lighthouse and Last Orbit, and removes the install. It doesn't start a model turn.

See `installer/runtime-notices.txt` for dependency versions, source and licenses. Public distribution still needs Developer ID signing, notarization and a clean download test on another Mac.

## Prepare a public release

These commands are for the maintainer. The default build signs the Mac launcher locally with Hardened Runtime. That signature has no Apple team ID, so the preview keeps the Python runtime's original signatures.

For distribution, set `SIGNING_IDENTITY` to the full **Developer ID Application** identity. The build signs native libraries, Python and the app in that order with Hardened Runtime and secure timestamps. It then checks the runtime and app signatures. See [Apple's distribution signing guide](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac).

```sh
python3.12 installer/build.py dist/turntable_gbc-1.4.0-py3-none-any.whl ../Turntable-Signed --identity "$SIGNING_IDENTITY"
python3.12 tests/install_mac.py ../Turntable-Signed/*.zip ../Turntable-Signed-Check
python3.12 tests/codex_camera.py ../Turntable-Signed/*.zip ../Turntable-Codex-Check
```

Only submit a tested build you're authorized to send to Apple. Use an existing notarytool Keychain profile for `NOTARY_PROFILE`. This step uploads the signed zip to Apple. Follow [Apple's notarization guide](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow).

```sh
xcrun notarytool submit ../Turntable-Signed/*.zip --keychain-profile "$NOTARY_PROFILE" --wait
```

Wait for **Accepted**. Check the submission log for warnings using the ID Apple returned. Staple the ticket to the app and create a fresh zip for distribution.

```sh
xcrun notarytool log "$SUBMISSION_ID" --keychain-profile "$NOTARY_PROFILE" ../notary-log.json
APP="../Turntable-Signed/Turntable Setup.app"
xcrun stapler staple "$APP"
xcrun stapler validate "$APP"
spctl --assess --type execute --verbose "$APP"
ditto -c -k --keepParent "$APP" ../Turntable-Setup-1.4.0-macOS-arm64.zip
```

Test that final zip by downloading and opening it on a clean Mac before sharing it. Confirm that Codex sees the skill and can build a game.
