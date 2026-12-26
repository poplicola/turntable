"""An extra cold-boot playthrough. Keep inputs, LCD frames and APU samples together."""

import shutil
import subprocess
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from fieldwork import digest, write
from reel import Camera
from soundcheck import audio_frame, downsample, waveform

# A 10 × 10 page holds five seconds at 20 fps. No encoder is needed to
# scrub these frames offline. Save the full 60 fps take too when possible.
STRIDE = 3
COLS = 10
PAGE = COLS * COLS
MAX_FRAMES = 3600


def misses(first, second, rings=None):
    """Compare actual crossings by gate. Aim toward the center on a retry."""
    notes = []
    flying = rings is not None
    names = ("Boost ring", "Brake ring") if flying else ("Late gate", "Early gate")
    for a, b in zip(first["gates"], second["gates"], strict=True):
        n = a["gate"]
        if n != b["gate"]:
            raise ValueError("Mismatched gate numbers")
        if a["hit"]:
            continue
        if flying:
            dx = rings[n - 1]["x"] - a["x"]
            dy = rings[n - 1]["height"] - a["height"]
        else:
            dx, dy = a["target"] - a["lane"], 0
        side, aim = [], []
        # Omit negligible drift when the other axis explains the miss.
        if abs(dx) * 2 >= abs(dy):
            side.append("left" if dx > 0 else "right")
            aim.append("right" if dx > 0 else "left")
        if abs(dy) * 2 >= abs(dx):
            side.append("low" if dy > 0 else "high")
            aim.append("up" if dy > 0 else "down")
        notes.append(
            {
                "label": ("Ring " if flying else "Gate ") + str(n),
                "first": f"{names[0]} {n}",
                "second": f"{names[1]} {n}",
                "side": " and ".join(side),
                "aim": " and ".join(aim),
                "recovered": b["hit"],
            }
        )
    return notes


class Take:
    def __init__(self, path, folder, stream):
        self.path = path
        self.folder = folder
        self.stream = stream
        self.camera = Camera(path.read_bytes())
        self.m = self.camera.m
        self.commands = []
        self.audio = bytearray()
        self.rgb = sha256()
        self.frames = 0
        self.start = None
        self.marks = []
        self.stills = []
        self.page = None
        self.pages = 0

    def roll(self):
        self.start = sum(c["frames"] for c in self.commands)

    def expect(self, ok, message):
        if not ok:
            raise RuntimeError(f"{message} at take frame {self.frames}")

    def hit(self, key, length=18):
        self.pad(4, key)
        self.pad(length - 4)

    def pad(self, n, buttons=""):
        if self.commands and self.commands[-1]["buttons"] == buttons:
            self.commands[-1]["frames"] += n
        else:
            self.commands.append({"buttons": buttons, "frames": n})
        if self.start is None:
            self.camera.pad(n, buttons)
            return
        self.expect(self.frames + n <= MAX_FRAMES, "Playtest exceeds 60 seconds")
        gb = self.camera.gb
        for _ in range(n):
            self.camera.pad(1, buttons)
            self.audio.extend(downsample(audio_frame(gb)[:, 0]).tobytes())
            rgb = gb.screen.ndarray[:, :, :3].tobytes()
            self.rgb.update(rgb)
            if self.stream:
                self.stream.write(rgb)
            if self.frames % STRIDE == 0:
                slot = self.frames // STRIDE % PAGE
                if not slot:
                    self.flush()
                    self.page = Image.new("RGB", (160 * COLS, 144 * COLS))
                self.page.paste(
                    gb.screen.image.convert("RGB"), (slot % COLS * 160, slot // COLS * 144)
                )
            self.frames += 1

    def mark(self, name):
        self.marks.append({"name": name, "frame": self.frames - 1})
        self.stills.append(self.camera.gb.screen.image.convert("RGB"))

    def flush(self):
        if self.page:
            self.page.save(self.folder / f"Page-{self.pages}.png", compress_level=2)
            self.pages += 1
            self.page = None

    def finish(self, ffmpeg, data):
        self.flush()
        if self.stills:
            sheet = Image.new("RGB", (len(self.stills) * 160, 144))
            for k, s in enumerate(self.stills):
                sheet.paste(s, (160 * k, 0))
            sheet.save(self.folder / "Moments.png")
        wav = self.folder / "Take.wav"
        levels = waveform(self.audio, wav)
        if self.stream:
            self.stream.close()
            args = [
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
                self.stream.name,
                "-i",
                str(wav),
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-vf",
                "scale=640:576:flags=neighbor",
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
                str(self.folder / "Take.mp4"),
            ]
            # Package an optional encode only after the encoder succeeds.
            if subprocess.run(args, check=False).returncode:
                print("MP4 unavailable. The paired player uses the LCD frames and WAV.")
                ffmpeg = None
        presentation = {
            "frames": self.frames,
            "marks": self.marks,
            "pages": self.pages,
            "video": bool(ffmpeg),
            "stride": STRIDE,
            "cols": COLS,
        }
        write(self.folder / "inputs.json", self.commands)
        data.update(
            sha256=digest(self.path),
            start=self.start,
            peak=max(levels),
            take=presentation,
            replay={
                "inputs": digest(self.folder / "inputs.json"),
                "display": self.rgb.hexdigest(),
                "audio": sha256(self.audio).hexdigest(),
            },
        )
        write(self.folder / "run.json", data)


@contextmanager
def recording(rom, folder):
    folder.mkdir()
    ffmpeg = shutil.which("ffmpeg")
    with TemporaryDirectory(dir=folder) as scratch:
        stream = (Path(scratch) / "take.rgb").open("xb") if ffmpeg else None
        take = Take(rom, folder, stream)
        data = {}
        try:
            yield take, data
            take.finish(ffmpeg, data)
        except Exception:
            take.camera.gb.screen.image.save(folder / "Stopped.png")
            write(folder / "inputs.json", take.commands)
            raise
        finally:
            take.camera.gb.stop(False)
            if stream:
                stream.close()
