"""Record a 15-second clip with native sound from actual CGB frames using only controller inputs."""

import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

import numpy as np
from channel.link import validate
from islands import B, verify_header
from PIL import Image
from soundcheck import audio_frame, monitor_level


class Camera:
    def __init__(self, rom):
        from pyboy import PyBoy

        self.gb = PyBoy(
            BytesIO(rom),
            window="null",
            sound_emulated=True,
            sound_sample_rate=48000,
            ram_file=BytesIO(bytes([255]) * 8192),
        )
        self.gb.set_emulation_speed(0)
        self.held = set()
        self.m = self.gb.memory
        self.shots = []
        self.audio = []
        self.cuts = set()
        self.splice = True

    def pcm(self):
        return audio_frame(self.gb) * 512

    def mix(self):
        if not self.audio or len(self.audio) != len(self.shots):
            raise RuntimeError("Incomplete audio take")
        samples = np.concatenate(self.audio).astype(np.float32)
        monitor_level(samples, 48000)
        fade = np.linspace(0, 1, 384)[:, None]
        for cut in self.cuts | {0, len(self.audio)}:
            i = cut * 800
            if cut:
                samples[i - 384 : i] *= fade[::-1]
            if cut < len(self.audio):
                samples[i : i + 384] *= fade
        return np.clip(samples, -32767, 32767).astype("<i2").tobytes()

    def pad(self, n, buttons="", record=False):
        now = set(buttons.split())
        for key in self.held - now:
            self.gb.button_release(key)
        for key in now - self.held:
            self.gb.button_press(key)
        self.held = now
        if not record:
            self.splice = True
            self.gb.tick(n, True, True)
        else:
            for j in range(n):
                if self.splice:
                    self.cuts.add(len(self.shots))
                    self.splice = False
                self.gb.tick(1, True, True)
                self.audio.append(self.pcm())
                self.shots.append(self.gb.screen.ndarray[:, :, :3].tobytes())

    def until(self, index, wanted, limit):
        for j in range(limit):
            if self.m[index] == wanted:
                return
            self.pad(1)
        raise ValueError(
            "The expected scene did not appear. Use a current Turntable ROM."
        )

    def islands(self, count):
        self.pad(192)
        self.pad(60, record=True)
        self.pad(4, "start")
        self.pad(15)
        # Keep the beginning and end of a long approach at native speed.
        intro = []
        sound = []
        for j in range(2400):
            if self.m[0xC500] != 4:
                break
            self.pad(1)
            sound.append(self.pcm())
            intro.append(self.gb.screen.ndarray[:, :, :3].tobytes())
        self.until(0xC500, 1, 120)
        self.cuts.add(len(self.shots))
        if len(intro) > 300:
            self.cuts.add(len(self.shots) + 156)
            sound = sound[:156] + sound[-144:]
            intro = intro[:156] + intro[-144:]
        self.audio.extend(sound)
        self.shots.extend(intro)
        self.pad(448 - len(intro), "b right", True)
        # Use fresh boots so a new map never needs someone else's save.
        if count == 1:
            self.pad(24, record=True)
            self.pad(110, "b left", True)
            self.pad(62, record=True)
        for i in ([1, count - 1] if count > 2 else list(range(count))):
            take = Camera(self.rom)
            try:
                take.pad(205)
                for j in range(i):
                    take.pad(4, "right")
                    take.pad(92)
                if take.m[0xC51B] != i:
                    raise ValueError("Could not select the next island")
                take.pad(5, "start")
                take.pad(35)
                if take.m[0xC500] == 4:
                    take.pad(5, "start")
                    take.pad(35)
                take.until(0xC500, 1, 120)
                take.pad(5, "start")
                take.pad(25)
                take.until(0xC500, 3, 60)
                take.pad(4, "up")
                take.pad(16)
                if not take.m[0xC53E]:
                    raise ValueError("This ROM needs the Lookout camera")
                take.pad(4, "a")
                take.pad(2)
                take.pad(74, record=True)
                take.pad(5, "select", True)
                take.pad(52, record=True)
                take.pad(5, "select", True)
                take.pad(60, record=True)
                self.cuts.update(len(self.shots) + i for i in take.cuts)
                self.shots.extend(take.shots)
                self.audio.extend(take.audio)
            finally:
                take.gb.stop(False)

    def race(self):
        self.pad(205)
        for i in range(3):
            if i:
                if self.m[0xC500] == 1:
                    self.pad(5, "start")
                    self.pad(15)
                self.pad(5, "b")
                self.pad(18)
                self.pad(5, "right")
                self.pad(18)
            if self.m[0xC500] != 0 or self.m[0xC507] != i:
                raise ValueError("Could not select the next race")
            self.pad(40, record=True)
            self.pad(4, "start", True)
            for j in range(256):
                lane = (self.m[0xC501] + 128) % 256 - 128
                dx = (self.m[0xC50D] - 2) * 16 - lane
                # Brake on short, sharp crossings. Avoid finishing a 3-gate
                # user course before recording its last frame.
                short = self.m[0xC50C] == 3
                speed = (
                    "b" if short or abs(dx) > 25 else "a" if self.m[0xC50C] >= 6 else ""
                )
                self.pad(
                    1,
                    (
                        speed + (" left" if dx < 0 else " right" if dx > 0 else "")
                    ).strip(),
                    True,
                )

    def dungeon(self,rom):
        # Use the on-cartridge route hints. Standalone browser exports don't
        # require a project directory. Leave a pause for the lantern cue.
        from depths.layout import COMMANDS
        self.pad(190)
        self.pad(50,"",True)
        def take(n,buttons=""):
            n=min(n,900-len(self.shots))
            if n:self.pad(n,buttons,True)
        take(3,"a")
        take(32)
        while len(self.shots)<900:
            mode=self.m[0xC500]
            if mode in (0,2):
                take(54)
                take(3,"a")
                take(36)
            elif mode==1:
                button=COMMANDS[self.m[0xC50C]]
                if not button:
                    raise RuntimeError("Missing dungeon guide action")
                if button=="a":take(36)
                take(3,button)
                take(52 if button=="a" else 28)
            else:
                raise RuntimeError("Unexpected dungeon mode while recording")
    def capture(self, rom):
        self.rom = rom
        try:
            if rom[0x4020:0x4028]==b"TTFLY001":
                from instruments import take
                take(self,rom)
            elif len(rom)==512*B:
                self.dungeon(rom)
            elif rom[0x8001:0x8009] == b"TTARCADE":
                from cabinet.lens import take

                take(self, rom)
            elif len(rom) == 32768:
                validate(rom)
                self.race()
            else:
                verify_header(rom)
                import questplay
                if questplay.installed(rom):
                    questplay.reel(self, rom)
                else:
                    pos = rom.index(b"TTRUN128", 0, B)
                    self.islands(rom[pos + 9])
        finally:
            self.gb.stop(False)
        if len(self.shots) != 900:
            raise RuntimeError("Incomplete take")
        return self.shots


def from_run(camera, path, run, end):
    """Use the last 900 recorded buttons or stop on a selected one-based frame."""
    from base64 import b64decode
    from consolekit.runs import encode,KEYS
    from itertools import groupby

    try:
        bits=b64decode(encode(path,path.read_bytes(),run))
        stop=len(bits) if end is None else end
        if not 1<=stop<=len(bits):
            raise ValueError(f"Choose a final frame between 1 and {len(bits)}")
        first=max(0,stop-900)
        # Keep the title and every camera move, skipping the emulator logo.
        if run=="opening" and stop>170:
            first=max(first,150)
        for record,span in ((False,bits[:first]),(True,bits[first:stop])):
            for mask,group in groupby(span):
                keys=" ".join(name for k,name in enumerate(KEYS) if mask&(1<<k))
                camera.pad(sum(1 for _ in group),keys,record)
        return camera.shots
    finally:
        camera.gb.stop(save=False)


def write(path, out=None, *, run=None, end=None):
    if end is not None and run is None:
        raise ValueError("Choose --run to set an ending frame")

    if path.stat().st_size not in (32768, 32 * B, 64 * B, 128 * B, 256 * B, 512 * B):
        raise ValueError("Choose a Turntable cartridge")
    rom = path.read_bytes()
    ffmpeg = shutil.which("ffmpeg")
    out = out or path.with_suffix(".mp4" if ffmpeg else ".gif")
    ext = out.suffix.lower()
    if ext not in (".gif", ".mp4"):
        raise ValueError("Use .mp4 or .gif")
    if ext == ".mp4" and not ffmpeg:
        raise ValueError("Choose .gif or install ffmpeg for MP4")
    if out.exists():
        raise FileExistsError("Choose a new clip name")
    if len(rom)==512*B or rom[0x4020:0x4028]==b"TTFLY001":
        from cartcheck import identify
        identify(rom)
    elif rom[0x8001:0x8009] == b"TTARCADE":
        from cabinet.lens import directory

        directory(rom)
    elif len(rom) == 32768:
        validate(rom)
    else:
        verify_header(rom)
    camera = Camera(rom)
    frames = camera.capture(rom) if run is None else from_run(camera,path,run,end)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / ("reel" + ext)
        if ext == ".mp4":
            audio = Path(td) / "game.pcm"
            audio.write_bytes(camera.mix())
            result = subprocess.run(
                [
                    ffmpeg,
                    "-nostdin",
                    "-loglevel",
                    "error",
                    "-f",
                    "rawvideo",
                    "-pixel_format",
                    "rgb24",
                    "-video_size",
                    "160x144",
                    "-framerate",
                    "60",
                    "-i",
                    "-",
                    "-f",
                    "s16le",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    "-i",
                    str(audio),
                    "-c:a",
                    "aac",
                    "-b:a",
                    "160k",
                    "-af",
                    "highpass=f=35,lowpass=f=12500,alimiter=limit=0.9:level=false:latency=true",
                    "-vf",
                    "scale=960:864:flags=neighbor",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "2",
                    "-crf",
                    "15",
                    "-movflags",
                    "+faststart",
                    str(tmp),
                ],
                input=b"".join(frames),
            )
            if result.returncode:
                raise RuntimeError("ffmpeg could not write H.264. Try .gif instead.")
        else:
            images = [
                Image.frombytes("RGB", (160, 144), f).resize(
                    (320, 288), Image.Resampling.NEAREST
                )
                for f in frames[::4]
            ]
            images[0].save(
                tmp,
                save_all=True,
                append_images=images[1:],
                loop=0,
                duration=([70, 60, 70] * 75)[:len(images)],
                optimize=False,
            )
        with out.open("xb") as dest, tmp.open("rb") as src:
            shutil.copyfileobj(src, dest)
    return out
