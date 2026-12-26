"""One motif across game scenes, the offline editor and the CGB player."""

from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import wave
from zipfile import ZipFile

import numpy as np

from channel.editor import preview_tables
from channel.rehearsal import record
from soundtrack import (
    BOOK, CONTOURS, THEMES, arrange, compile_track, match_signature, score_pair, score_phrase, spelling,
)
from studio import collect

ROOT = Path(__file__).resolve().parents[1]


class ThemeBook(unittest.TestCase):
    def test_stage_forms_keep_the_clock_and_identity(self):
        for theme in THEMES:
            backing = compile_track(theme, theme)
            for i in range(len(CONTOURS)):
                melodies = set()
                for stage in range(15):
                    score = arrange(i, theme, stage)
                    table = compile_track(score, theme)
                    self.assertEqual(table[1], backing[1] + (i + stage % 5) % 3 - 1)
                    self.assertEqual(table[2:4], backing[2:4])
                    self.assertEqual(table[80:], backing[80:])
                    self.assertEqual(bytes(n for n in table[16:24] if n)[:3], table[8:11])
                    self.assertEqual(table[4:7], bytes(n + 12 for n in table[8:11]))
                    self.assertGreater(table[4], table[12])
                    self.assertGreater(table[12], table[13])
                    self.assertTrue(set("abc") <= set(BOOK[theme]["lines"][stage][8:].lower()))
                    melodies.add(table[16:80])
                self.assertEqual(len(melodies), 15, theme)

    def test_generated_maps_dont_repeat_a_melody(self):
        for i in range(len(CONTOURS)):
            melodies = set()
            for stage in range(5):
                day, night, sky = {}, {}, {}
                score_pair((day, night), sky, stage, i)
                for world in (day, night, sky):
                    music = world["music"]
                    melodies.add(music["notes"])
                    tempo = arrange(i, music["theme"], stage)["frames"]
                    self.assertEqual(music["frames"], tempo + (world is sky))
            self.assertEqual(len(melodies), 15)

    def test_older_opening_still_extends_and_custom_parts_stay_explicit(self):
        # A Harbor pickup saved in an earlier kit.
        old = {"theme": "harbor", "cues": {"pickup": "D5 F#5 A5"}}
        self.assertEqual(match_signature(old), CONTOURS.index((0, 2, 4)))
        self.assertIsNone(match_signature({"theme": "harbor", "cues": {"pickup": "F4 A4"}}))
        for bad in (None, (1, 2), (True, 2, 3), (0, 1, -1), (1, 2, 9)):
            with self.assertRaises(ValueError):
                score_phrase(bad, "harbor")

    def test_actual_chip_frequencies_follow_the_phrase(self):
        # Follow E4 G4 C#5 with the native player, including its changes of
        # pace and the octave-up cue. Ignore the lower bass in mixed takes.
        score = compile_track(score_phrase([1, 3, 6], "harbor"), "harbor")
        pitches = preview_tables()["pitches"]
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "sound"
            files = record(score, False, base)
            for kind, frames, notes, low in (
                ("title", (0, 34, 51), score[8:11], 250),
                ("run", (0, 34, 51), score[8:11], 250),
                ("rush", (0, 31, 45), score[8:11], 250),
                ("ending", (72, 90, 99), score[8:11], 250),
                ("pickup", (0, 5, 10), score[4:7], 0),
                ("hurt", (0, 5, 10), score[12:15], 0),
                ("clear", (0, 9, 18, 27), score[8:12], 0),
            ):
                with wave.open(str(base / files[kind])) as wav:
                    self.assertEqual(wav.getframerate(), 24000)
                    samples = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
                for n, start in zip(notes, frames, strict=True):
                    end = start + (7 if low else 5)
                    signal = samples[400 * (start + 1) : 400 * end]
                    bins = np.fft.rfftfreq(8192, 1 / 24000)
                    power = np.abs(np.fft.rfft(signal * np.hanning(len(signal)), 8192))
                    power[bins < low] = 0
                    hz = bins[np.argmax(power)]
                    expected = 131072 / (2048 - pitches[n])
                    self.assertLess(abs(hz / expected - 1), 0.025, (kind, spelling(n), hz))


@unittest.skipUnless(shutil.which("node"), "Node is optional")
class ThemeEditor(unittest.TestCase):
    def node(self, code, **extra):
        package = dict(kit=collect(ROOT / "islands"), pitches=[spelling(i) for i in range(61)])
        source = """
const assert=require('node:assert/strict'),fs=require('fs');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const {kit,pitches}=data,clone=o=>JSON.parse(JSON.stringify(o));
"""
        source += (ROOT / "channel/score.js").read_text(encoding="utf-8")
        source += (ROOT / "channel/suite.js").read_text(encoding="utf-8") + "\n" + code
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "check.cjs"
            script.write_text(source, encoding="utf-8")
            return subprocess.run(
                ["node", str(script)], input=json.dumps({**package, **extra}).encode(),
                stdout=subprocess.PIPE, check=True, timeout=30,
            ).stdout

    def test_native_and_browser_authors_match_with_key_changes(self):
        cases = []
        for theme in THEMES:
            for take in range(15):
                for shift in (-5, 0, 5):
                    variant = take % 3
                    setting = dict(theme="auto", transpose=shift, tone="bell", variation=False)
                    before = compile_track(setting, theme, variant)
                    call = [(take + 1) % 9, 0, 8]
                    score = score_phrase(call, theme, take, before[2] >> 4)
                    cases.append([
                        dict(setting=setting, fallback=theme, variant=variant, take=take,
                             preset=list(compile_track("auto", theme, variant))),
                        call, {**setting, **score},
                        list(compile_track({**setting, **score}, theme, variant)),
                    ])
        self.node("""
for(const [t,call,expected,bytes] of data.cases){
 const row=suiteRow(t,0),music=phraseFor(row,call);
 assert.deepEqual(music,expected);
 assert.deepEqual([...compile({music},t)],bytes);
 assert.deepEqual(opening(suiteRow({...t,setting:music},0)),call);
 for(const [style,n] of [['quick',2],['ripple',4]]){
  const signals=phraseFor(row,call,style,false);
  assert.equal(signals.cues.pickup.split(' ').length,n);
  assert.equal(signals.notes,undefined);
  compile({music:signals},t)
 }
}
""", cases=cases)

    def test_protection_and_switches(self):
        self.node("""
for(const [i,t] of kit.tracks.entries()){
 const row=suiteRow(t,i),copy=JSON.stringify(t);
 assert.equal(row.selected,!t.setting.notes&&!t.setting.cues);
 assert.deepEqual(phraseFor(row,[1,2,3],'keep').cues,t.setting.cues);
 assert.equal(phraseFor(row,[1,2,3],'quick',false).notes,t.setting.notes);
 assert.equal(copy,JSON.stringify(t))
}
for(const setting of ['off','effects']){
 const r=suiteRow({...kit.tracks[0],setting},0);
 assert(!r.selected&&!r.music);
 assert.equal(phraseFor(r,[1,2,3]),setting)
}
const setting={theme:'harbor',sfx:false,cues:{pickup:'A4 F4'},groove:'none',frames:28};
const row=suiteRow({...kit.tracks[0],setting},0);
const {notes,...rest}=phraseFor(row,[4,0,2],'quick');
assert.deepEqual(rest,setting);
""")

    def test_archive_keeps_all_paths_and_story(self):
        story = '{"title":"Across the sea · 海"}\n'
        data = self.node("""
assert.throws(()=>mapArchive([{label:'../unsafe.json',data:{}}],[]));
mapArchive(kit.files,[{label:'quest/story.json',text:data.story}]).arrayBuffer()
 .then(buf=>process.stdout.write(Buffer.from(buf)));
""", story=story)
        files = collect(ROOT / "islands")["files"]
        with ZipFile(BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(len(archive.namelist()), len(files) + 1)
            self.assertEqual(archive.read("maps/quest/story.json").decode(), story)
            for f in files:
                self.assertEqual(json.loads(archive.read("maps/" + f["label"])), f["data"])


if __name__ == "__main__":
    unittest.main()
