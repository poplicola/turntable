# Sunspire with a navigator

Two Game Boy Color cartridges share a flight. The pilot steers. The navigator sees the next two calls and taps A as the bar turns gold. A mark only counts if the pilot flies through the ring. Eight lights get you home.

[Download the offline games](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Play.zip), unzip the folder and open **Turntable/Navigator.html**. Choose **Play together**. The pilot uses WASD and presses G to start. The navigator uses K to mark and Left or Right to turn the chart. **Watch & take over** lets you join a flight in progress.

## Build both cartridges

Use Python 3.12 with the [Horizon requirements](../../requirements.txt), a C++17 compiler and GBDK 4.6. The [Horizon kit](https://github.com/poplicola/turntable/releases/download/horizon-preview.2/Turntable-Horizon.zip) includes the Wind-Atlas folder. If you're working from Git, copy that folder into horizon. Run this from there with a new output name.

    python3 skyway/linked/build.py Wind-Atlas Pair --gbdk /path/to/gbdk

Use **Pair/Wind-Atlas-Linked.gbc** for the pilot and **Pair/Crew-Deck.gbc** for the navigator. The builder reads the same campaign data as [Flight School](../README.md) and links a separate pilot program. The paired game flies the original 1,080 views without the solo detours. Its chart, twelve calls and crossing times all match [this route](course.json). If you change the course, update the pilot's route header, the deck chart and the host calls together.

## How they talk

Each cartridge sends six bytes per exchange. The [pilot](pilot/pair_link.c) advances the crossing count even when the player misses. That lets the [deck](deck/navigator.h) show the next direction without inferring it from the score. If you’re testing the link, check mark acknowledgments. The pilot can fly alone after a disconnect.

## Try the Mac navigator

The [Mac client](host/navigator.py) can take the second player's place. I tested the protocol in software. A physical adapter and cable still need a test.

Install pyserial in your Python environment and run the following commands from the Horizon folder. With no port selected, both commands list devices.

    python3 -m pip install pyserial
    python3 skyway/linked/host/gblink.py
    python3 skyway/linked/host/navigator.py

Follow the [GB-Link v3 hardware guide](https://github.com/GB-Link/GBLink-Firmware/blob/v3.0.0/README.md). Close other clients, turn off the pilot and set PORT to the exact serial device from the list. With the pilot still off, run the command below. Wait for **Ready** to power it on. At **Linked**, press A on the pilot. Press Return at each TAP.

    python3 skyway/linked/host/navigator.py --port "$PORT" --pilot-off
