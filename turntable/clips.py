"""Three phone and desktop edits of one verified cartridge capture."""

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .build import dump, staging
from .movie import HIGHLIGHT, RATE, _capture, capture_ranges, read_capture

LAYOUTS = {"horizontal": (1920, 1080, 7), "square": (1080, 1080, 6), "portrait": (1080, 1920, 6)}


def _matte(image, width, height, scale):
    # Use only the landscape behind the play area. Never crop the live panel.
    field = ImageOps.fit(image.crop((0, 10, 160, 105)), (width // 12, height // 12))
    tint = Image.new("RGB", field.size, "#081024")
    field = Image.blend(field.filter(ImageFilter.GaussianBlur(13)), tint, 0.64)
    matte = field.resize((width, height), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(matte)
    x, y = (width - 160 * scale) // 2, (height - 144 * scale) // 2
    for gap, color in ((12, "#425360"), (10, "#06111e")):
        draw.rectangle((x - gap, y - gap, width - x + gap - 1, height - y + gap - 1), fill=color)
    return matte


def _encode(temp, destination, layout, peak, repeat):
    width, height, scale = LAYOUTS[layout]
    gain = min(6.0, 96 / max(1, peak))
    loop = ["-stream_loop", "-1"] if repeat else []
    # Repeat short captures intact. A static matte remains outside the LCD.
    args = [
        shutil.which("ffmpeg"),
        "-nostdin",
        "-v",
        "error",
        *loop,
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "160x144",
        "-framerate",
        RATE,
        "-i",
        "rgb",
        *loop,
        "-f",
        "s16le",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-i",
        "audio",
        "-i",
        "matte.png",
        "-filter_complex",
        (
            f"[0:v]fps=60,tpad=stop_mode=clone:stop_duration=0.15,scale={160 * scale}:{144 * scale}:flags=neighbor,format=yuv420p[play];"
            "[2:v]format=yuv420p,loop=loop=-1:size=1:start=0,settb=1/60,setpts=N,fps=60[base];"
            "[base][play]overlay=x=(W-w)/2:y=(H-h)/2:shortest=1[out]"
        ),
        "-map",
        "[out]",
        "-map",
        "1:a",
        "-t",
        "15",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "16",
        "-threads",
        "3",
        "-pix_fmt",
        "yuv420p",
        "-af",
        f"highpass=f=38,volume={gain:.3f},alimiter=limit=0.93:latency=1,apad,afade=t=out:st=14.98:d=0.02",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(destination.resolve()),
    ]
    result = subprocess.run(args, cwd=temp, capture_output=True, timeout=300, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-500:])
    still = destination.with_suffix(".png")
    result = subprocess.run(
        [
            args[0],
            "-nostdin",
            "-v",
            "error",
            "-ss",
            "7.5",
            "-i",
            str(destination),
            "-frames:v",
            "1",
            str(still),
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-500:])
    with Image.open(still) as frame:
        if frame.size != (width, height):
            raise RuntimeError("Encoded frame has unexpected dimensions")
        frame.verify()


def clips(folder, output, layout="all", *, buttons=None, cuts=None):
    if layout not in (*LAYOUTS, "all"):
        raise ValueError("Choose horizontal, square, portrait or all")
    folder = Path(folder)
    report, rom, sha, actions, end, custom = read_capture(folder, buttons)
    tests = report.get("chapters") or [report.get("gameplay", {})]
    if not custom and not all(t.get("won") for t in tests):
        raise ValueError("Build and verify the game before capturing clips")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("MP4 export needs FFmpeg on PATH")
    spans = capture_ranges(folder, report, actions, end, custom, buttons, cuts)
    with staging(output) as dest, tempfile.TemporaryDirectory(dir=dest) as tmp:
        temp = Path(tmp)
        count, peak = _capture(rom, actions, spans, temp, require_title=not custom)
        with (temp / "rgb").open("rb") as handle:
            handle.seek((count // 2) * 160 * 144 * 3)
            image = Image.frombytes("RGB", (160, 144), handle.read(160 * 144 * 3))
        repeat = count < HIGHLIGHT - 6
        result = {
            "rom_sha256": sha,
            "ranges": spans,
            "frames": count,
            "audio_peak": peak,
            "seconds": 15,
            "repeats_short_capture": repeat,
            "movies": [],
        }
        for name, shape in LAYOUTS.items():
            if layout not in ("all", name):
                continue
            _matte(image, *shape).save(temp / "matte.png")
            path = dest / f"{name}.mp4"
            _encode(temp, path, name, peak, repeat)
            result["movies"].append(
                {
                    "file": path.name,
                    "still": path.stem + ".png",
                    "width": shape[0],
                    "height": shape[1],
                }
            )
        dump(dest / "clips.json", result)
    return {"folder": str(Path(output).expanduser().resolve()), **result}
