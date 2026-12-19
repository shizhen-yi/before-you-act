"""Check the standalone comparison against the published meetings and CLI."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "eval" / "owner-pairs"
HTML = (ROOT / "compare.html").read_text(encoding="utf-8")
DATA = HTML.split('id="data">', 1)[1].split("</script>", 1)[0]
LOGIC = HTML.split('<script id="scoring">', 1)[1].split("</script>", 1)[0]


class BrowserComparison(unittest.TestCase):
    def test_reference_material(self):
        data = json.loads(DATA)
        cases = (ROOT / "cases.jsonl").read_text(encoding="utf-8")
        self.assertEqual(data["cases"], [json.loads(line) for line in cases.splitlines()])
        key = json.loads((ROOT / "answers.json").read_text(encoding="utf-8"))
        self.assertEqual(data["answers"], key)
        for case in data["cases"]:
            gloss = data["gloss"][case["id"]]
            self.assertEqual(len(gloss["turns"]), len(case["turns"]))
            for part in [gloss["task"], gloss["reason"], *gloss["turns"]]:
                self.assertTrue(part.strip())

    @unittest.skipUnless(shutil.which("node"), "requires Node.js 18+")
    def test_javascript_scorer_against_python(self):
        driver = """
const {parse, compare, example} = createScorer(JSON.parse(require('fs').readFileSync(0, 'utf8')));
const a = example('first'), b = example('last');
const swaps = [a + a, a.slice(a.indexOf('\\n') + 1), a.replace('"id"', '"id":"m01","id"'),
               a.replace('"owner"', '"owner":null,"owner"'), a + ' '.repeat(65536)];
for (const bad of swaps) {
    let rejected = false;
    try {parse(bad);} catch {rejected = true;}
    if (!rejected) throw new Error('Invalid predictions accepted');
}
console.log(JSON.stringify(compare(parse(a), parse(b))));
"""
        web = subprocess.run(
            ["node", "-e", LOGIC + driver], input=DATA, text=True, encoding="utf-8",
            capture_output=True, timeout=10, check=True,
        )
        cli = subprocess.run(
            [sys.executable, "-B", str(ROOT / "score.py"), "--baseline", "last",
             "--against-baseline", "first"],
            text=True, encoding="utf-8", capture_output=True, timeout=10,
        )
        self.assertEqual(cli.returncode, 1, cli.stderr)
        self.assertEqual(json.loads(web.stdout), json.loads(cli.stdout))
