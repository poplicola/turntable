"""A deep battle that exceeded the editor's breadth-first search budget."""

import json
import shutil
import subprocess
import unittest

from cabinet.build import ROOT
from cabinet.remix import series
from cabinet.rules import Board


@unittest.skipUnless(shutil.which("node"), "Node is optional")
class BattleRoute(unittest.TestCase):
    def test_handheld_and_editor_agree(self):
        stages = series("tactics", 15, "holdout 87")["stages"]
        routes = [Board("tactics", s).solve() for s in stages]
        cases = [*stages, dict(stages[-1], limit=len(routes[-1])-1)]
        js = (ROOT / "rules.js").read_text(encoding="utf-8") + """
const stages=JSON.parse(require('fs').readFileSync(0,'utf8'));
console.log(JSON.stringify(stages.map(s=>board("tactics",s).solve())));
"""
        out = subprocess.check_output(
            ["node", "-e", js], input=json.dumps(cases).encode(), timeout=30
        )
        self.assertEqual(json.loads(out), [*routes, None])
