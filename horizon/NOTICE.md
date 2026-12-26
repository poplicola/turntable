# Credits

Turntable is an independent project by Jay Margalus. The original code and example artwork are available under the [MIT License](LICENSE). Keep that notice with copies of the kit. The exporter includes it in the ROM. Your map and your original contributions remain yours.

[Benj Edwards’ BX3D](https://bxfoundry.com/bx3d/) inspired the camera experiment that grew into [Hollow Mountain](https://jaymargalus.com/thing-a-day/hollow-mountain/). Turntable uses its own island art, terrain renderer and game code. I used OpenAI Codex to help write and test it.

Benj Edwards’ [River Fork inspector](https://bxfoundry.com/bx3d/oblo_inspector/) and [Dirtyness Racing](https://bxfoundry.com/dirtyness/) prompted the cartridge viewer and the experiment with bending scenery. Turntable’s viewer, racing code and artwork are original.

The bundled cartridge runtimes were linked with [GBDK 2020 4.6.0](https://github.com/gbdk-2020/gbdk-2020/releases/tag/4.6.0). See the [library linking exception](notices/GBDK.txt) and [SDCC notice](notices/SDCC.txt). These components retain their respective terms.

The workshop uses NumPy and Pillow to build the terrain. PyBoy plays each game from the title through the final voyage. You install those packages separately on the first run.

## Browser player

The Game Boy cartridge works on its own. HTML players also contain a WebAssembly build of [mGBA 0.10.5](https://github.com/mgba-emu/mgba/releases/tag/0.10.5) by Jeffrey Pfau and contributors (MPL 2.0), blip_buf by Shay Green (LGPL 2.1 or later) and inih by Ben Hoyt. Use the download in the player’s **Offline player** section for the corresponding source, license texts, modifications and rebuild instructions. The same archive lives in [consolekit/source.zip](consolekit/source.zip). Keep that archive and the notices with the player.

Turntable is not affiliated with Nintendo, ModRetro, OpenAI or BX Foundry.
