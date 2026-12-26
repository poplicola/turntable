"""Drive real ROMs from a cold start. No state editing or save injection."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
import numpy as np
from PIL import Image
from soundcheck import waveform, audio_frame, downsample, monitor_level

DIRECTIONS = ("up", "right", "down", "left")
AIM = (0, 2, 4, 6, 1, 3, 5, 7)


class Driver:
    def __init__(self, rom):
        from pyboy import PyBoy

        self.gb = PyBoy(
            BytesIO(rom), window="null", sound_emulated=True, sound_sample_rate=48000
        )
        self.gb.set_emulation_speed(0)
        self.m = self.gb.memory
        self.held = set()
        self.commands = []
        self.pcm = bytearray()
        self.frames = []
        self.shots = []
        self.markers = []
        self.cut = []
        self.compact = False
        self.keep = 0

    def pad(self, frames, buttons=""):
        gb = self.gb
        pressed = set(buttons.split())
        for key in sorted(pressed - self.held):
            gb.button_press(key)
        for key in sorted(self.held - pressed):
            gb.button_release(key)
        self.held = pressed
        self.commands.append(dict(buttons=buttons, frames=frames))
        for _ in range(frames):
            gb.tick(1, True, True)
            self.frames.append(
                gb.screen.image.convert("RGB").tobytes()
                if not self.compact or len(self.frames) < self.keep
                else None
            )
            self.pcm.extend(downsample(audio_frame(gb)[:, 0]).tobytes())

    def hit(self, key, t=14):
        self.pad(4, key)
        self.pad(t - 4)

    def expect(self, value, what):
        if not value:
            raise RuntimeError(
                f"{what} at {len(self.frames)}. State {self.m[0xC500:0xC51D]}"
            )

    def photo(self, label):
        self.markers.append(
            dict(label=label, frame=len(self.frames), state=list(self.m[0xC500:0xC51D]))
        )
        self.shots.append(self.gb.screen.image.convert("RGB"))

    def turn(self, key="right"):
        a = self.m[0xC502]
        self.hit("b " + key, 46)
        self.expect(
            self.m[0xC502] == (a + (16 if key == "right" else -16)) % 64, "rotation"
        )

    def stage(self, num, b, solution):
        m = self.m
        self.expect(m[0xC500] == 1 and m[0xC503] == num and m[0xC501] == b.a, "start")
        self.photo(b.spec["name"])
        clip = len(self.frames)
        if self.compact and num in self.featured:
            self.keep = clip + self.span
        self.turn("right" if num % 2 == 0 else "left")
        val = b.init
        for i, cmd in enumerate(solution):
            angle = m[0xC502] // 16
            if b.mode == "golf":
                d, force = cmd
                steps = (AIM[d] + angle * 2 - m[0xC511]) % 8
                for _ in range(min(steps, 8 - steps)):
                    self.hit("right" if steps <= 4 else "left", 8)
                delta = force - m[0xC512]
                for _ in range(abs(delta)):
                    self.hit("up" if delta > 0 else "down", 8)
                self.hit("a", 80)
            else:
                self.hit(
                    DIRECTIONS[(cmd + angle) % 4]
                    if cmd < 4
                    else "a"
                    if cmd == 4
                    else "b a",
                    21 if b.mode == "slide" else 15,
                )
            val = b.step(val, cmd)
            self.expect(
                m[0xC501] == val[0] and m[0xC504] == i + 1,
                f"{b.spec['name']} {i + 1} {cmd} expected {val}",
            )
            if b.mode == "tactics":
                self.expect(
                    m[0xC509] == val[4]
                    and all(
                        m[0xC50B + j] == p and m[0xC50E + j] == life
                        for j, (p, life) in enumerate(val[3])
                    ),
                    "skirmish",
                )
            if i == len(solution) // 2:
                self.photo("action")
        self.expect(m[0xC500] == 2, "clear")
        self.photo("clear")
        self.pad(130 if m[0xC601] == m[0xC602] else 45)
        if not self.compact or num in self.featured:
            self.cut.append((clip, len(self.frames)))

    def run(self, boards):
        self.pad(210)
        for num, (b, rec, sol) in enumerate(boards):
            if rec[1] == 1:
                if num:
                    self.hit("right", 36)
                self.photo("title")
                self.hit("a", 23)
                self.expect(self.m[0xC500] == 5, "guide")
                self.photo("guide")
            self.hit("start", 30)
            self.stage(num, b, sol)
            if rec[1] == rec[2]:
                self.hit("start", 34)
        self.expect(self.m[0xC500] == 0, "return to menu")

    def save(self, out):
        (out / "inputs.json").write_text(json.dumps(self.commands, indent=2))
        (out / "checkpoints.json").write_text(json.dumps(self.markers, indent=2))
        sheet = Image.new("RGB", (160 * 5, 144 * ((len(self.shots) + 4) // 5)))
        for i, img in enumerate(self.shots):
            sheet.paste(img, (160 * (i % 5), 144 * (i // 5)))
        sheet.save(out / "play.png")
        waveform(self.pcm, out / "audio.wav")


def verify(rom, boards, out, compact=False):
    driver = Driver(rom)
    driver.compact = compact
    driver.featured = [i for i, (_, r, _) in enumerate(boards) if r[1] == min(2, r[2])]
    if len(driver.featured) == 1:
        driver.featured = sorted({0, len(boards) // 2, len(boards) - 1})
    driver.span = min(300, 900 // len(driver.featured))
    try:
        driver.run(boards)
    except Exception:
        driver.photo("failure")
        raise
    finally:
        driver.gb.stop(False)
        driver.save(out)
    return driver


def movie(driver, out):
    """Keep each cut contiguous with game audio from those exact frames."""
    ff = shutil.which("ffmpeg")
    if not ff:
        print("Install ffmpeg for MP4. See play.png and audio.wav for this build.")
        return
    frames = []
    track = bytearray()
    for lo, hi in driver.cut:
        end = min(hi, lo + driver.span)
        # Brief fades at the edit points prevent clicks without replacing the music.
        raw = np.frombuffer(driver.pcm[lo * 800 : end * 800], "<i2").astype(np.float32)
        monitor_level(raw, 24000)
        ramp = np.linspace(0, 1, min(360, len(raw) // 2))
        raw[: len(ramp)] *= ramp
        raw[-len(ramp) :] *= ramp[::-1]
        track.extend(raw.astype("<i2").tobytes())
        frames.extend(driver.frames[lo:end])
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "sound.pcm"
        path.write_bytes(track)
        command = [
            ff,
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
            "24000",
            "-ac",
            "1",
            "-i",
            str(path),
            "-c:a",
            "aac",
            "-b:a",
            "128k",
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
            str(out / "game.mp4"),
        ]
        if subprocess.run(command, input=b"".join(frames)).returncode:
            raise RuntimeError("ffmpeg could not write H.264. Try --no-video.")
