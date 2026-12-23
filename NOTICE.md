# Credits

Turntable is an independent project by Jay Margalus. The original code and example artwork are available under the [MIT License](LICENSE). Keep that notice with copies of the kit. The exporter includes it in the ROM. Your map and your original contributions remain yours.

[Benj Edwards’ BX3D](https://bxfoundry.com/bx3d/) inspired the camera experiment that grew into [Hollow Mountain](https://jaymargalus.com/thing-a-day/hollow-mountain/). Turntable uses its own island art, terrain renderer and game code. I used OpenAI Codex to help write and test it.

The bundled cartridge runtime was linked with [GBDK 2020 4.6.0](https://github.com/gbdk-2020/gbdk-2020/releases/tag/4.6.0). See the [library linking exception](notices/GBDK.txt) and [SDCC notice](notices/SDCC.txt). These components retain their respective terms.

The Python package installs its dependencies separately. Turntable Setup for Mac includes a private Python runtime and the PyBoy emulator, including PyBoy’s own replacement startup code. See `installer/runtime-notices.txt` in the source kit or `Contents/Resources/runtime-notices.txt` inside the Mac app for the licenses and PyBoy source. Neither edition ships Nintendo boot ROMs, proprietary game assets or player saves.

Turntable is not affiliated with Nintendo, ModRetro, OpenAI or BX Foundry.
