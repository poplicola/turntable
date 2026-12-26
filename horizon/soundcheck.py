"""Monitor the emulator's actual output while the controller test plays."""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

CUES = (
    "none",
    "start",
    "pickup",
    "damage",
    "clear",
    "loss",
    "turn",
    "takeoff",
    "landing",
    "gate",
    "shot",
    "hit",
    "boost",
    "spray",
    "warning",
    "step",
    "last chance",
    "gust warning",
)
MIX = ("title", "play", "fast", "duel", "pause", "win", "loss", "lookout", "ending")


def audio_frame(gb):
    """Align 48 kHz stereo samples with one frame of the 60 fps recording."""
    samples = gb.sound.ndarray
    if len(samples) < 2:
        raise RuntimeError("Missing audio from PyBoy")
    if len(samples) != 800:
        samples = samples[np.arange(800) * len(samples) // 800]
    return samples.astype(np.int16)


def downsample(left):
    # Both outputs carry the same voices. Average pairs to 24 kHz mono.
    return ((left[0::2] + left[1::2]) * 256).astype("<i2")


def mark_pairs(row):
    """Find cues close enough to deserve a listen, independent of mix volume."""
    events = row["cues"]
    for first, second in zip(events, events[1:]):
        gap = second["frame"] - first["frame"]
        if gap < 15:
            first["followed_by"] = second["name"]
            first["gap_frames"] = gap


class Monitor:
    def __init__(self, gb):
        self.gb = gb
        self.entries = []
        self.clips = []
        self.entry = None
        self.frames = 0
        self.last_cue = None

    def start(self, name, setting, profile="", race=False):
        self.race = race
        self.entry = dict(
            name=name,
            profile=profile,
            frame=self.frames,
            frames=0,
            audible=0,
            peak=0,
            setting=setting,
            sections=[],
            cues=[],
        )
        self.entries.append(self.entry)
        self.clips.append(bytearray())
        self.last_cue = self.gb.memory[0xC552]

    def tick(self, n):
        for _ in range(n):
            self.gb.tick(1, True, True)
            self.frames += 1
            e = self.entry
            if e is None:
                continue
            # Stop at the return to the chart, before the next track starts.
            if ("win" in e["sections"] or "ending" in e["sections"]) and self.gb.memory[0xC500] == 0:
                self.entry = None
                continue
            left = audio_frame(self.gb)[:, 0]
            span = int(left.max() - left.min())
            if span:
                e["audible"] += 1
            e["peak"] = max(e["peak"], span)
            section = MIX[self.gb.memory[0xC553]]
            if (
                e["setting"] == "off"
                and section == "play"
                and e["frames"] > 6
                and self.gb.memory[0xFF26] & 15
            ):
                raise RuntimeError("Active channel in silent scene " + e["name"])
            if section not in e["sections"]:
                e["sections"].append(section)
            counter = self.gb.memory[0xC552]
            if self.last_cue != counter:
                signal = CUES[self.gb.memory[0xC555]]
                if self.race:
                    signal = {
                        "pickup": "target reached",
                        "warning": "miss",
                        "clear": "finish",
                        "landing": "brake",
                    }.get(signal, signal)
                else:
                    signal = {"gate": "signal", "clear": "victory"}.get(signal, signal)
                e["cues"].append(dict(frame=e["frames"], name=signal))
            self.last_cue = counter
            self.clips[-1].extend(downsample(left).tobytes())
            e["frames"] += 1

    def save(self, folder):
        folder = Path(folder)
        sounds = folder / "audio"
        sounds.mkdir()
        data = []
        failures = []
        for i, (e, raw) in enumerate(zip(self.entries, self.clips, strict=True)):
            mark_pairs(e)
            filename = f"audio/{i + 1:02d}.wav"
            e["file"] = filename
            e["seconds"] = round(e["frames"] / 60, 2)
            peaks = waveform(raw, folder / filename)
            e["status"] = "silent by choice" if e["setting"] == "off" else "captured"
            if e["setting"] != "off" and not e["audible"]:
                failures.append(e["name"])
                e["status"] = "unexpected silence"
            data.append({**e, "levels": peaks})
        (folder / "audio.json").write_text(json.dumps(self.entries, indent=2) + "\n")
        page(folder, data)
        if failures:
            raise RuntimeError("No game sound captured for " + ", ".join(failures))


def monitor_level(pcm, rate):
    """Keep one gain for recordings and video. Leave room for AAC peaks."""
    radius = rate // 100
    padding = [(radius, radius)] + [(0, 0)] * (pcm.ndim - 1)
    running = np.cumsum(np.pad(pcm, padding, "edge"), axis=0, dtype=np.float64)
    span = radius * 2
    pcm -= (running[span:] - running[:-span]) / span
    pcm *= min(2.5, 26000 / max(1.0, float(np.max(np.abs(pcm)))))


def waveform(raw, filename):
    # Remove the DC offset of the unsigned hardware mixer. No
    # instruments, replacement sounds or timing changes are added.
    pcm = np.frombuffer(raw, "<i2").astype(np.float32)
    if not len(pcm):
        raise RuntimeError("Empty sound capture")
    monitor_level(pcm, 24000)
    ramp = np.linspace(0, 1, min(len(pcm) // 2, 180))
    pcm[: len(ramp)] *= ramp
    pcm[-len(ramp) :] *= ramp[::-1]
    with wave.open(str(filename), "wb") as w:
        w.setparams((1, 2, 24000, len(pcm), "NONE", ""))
        w.writeframes(np.clip(pcm, -32767, 32767).astype("<i2").tobytes())
    peaks = [round(float(np.abs(x).max())) for x in np.array_split(pcm, 180)]
    return peaks


def page(folder, data):
    template = Path(__file__).with_name("listen.html").read_text()
    voices = (Path(__file__).parent / "channel/voices.js").read_text(encoding="utf-8")
    template = template.replace("/*VOICES*/", voices)
    payload = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    (folder / "Listen.html").write_text(template.replace("/*AUDIO*/", payload))
