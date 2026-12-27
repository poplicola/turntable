"""Terrain imports apply the same waterfall field rules as the compiler."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from orbit128 import world

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "sculpt" / "tools.js"


class CascadeEditor(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Optional editor schema parity")
    def test_waterfall_field_matches_compiler(self):
        base = json.loads((ROOT / "examples" / "cascade-reach.json").read_text())
        cases = [base, {k: v for k, v in base.items() if k != "waterfalls"}]
        cases += [dict(base, waterfalls=value) for value in
                  ([], None, False, 0, "", {}, "bad", [None], base["waterfalls"] * 3)]
        expected = []
        for case in cases:
            try:
                world.validate(case)
                expected.append(True)
            except world.WorldError:
                expected.append(False)
        source = TOOLS.read_text()
        helper = source[source.index("const fallEdges="):source.index("function focusPoints()")]
        script = helper + """
const fs = require('fs');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(w => !waterfallProblem(w))));
"""
        actual = json.loads(subprocess.check_output(
            ["node", "-e", script], input=json.dumps(cases).encode(), timeout=10))
        self.assertEqual(actual, expected)
