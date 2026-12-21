import subprocess
import unittest
from pathlib import Path

if __package__:
    from .native_variant import variant
else:
    from native_variant import variant

ROOT = Path(__file__).resolve().parents[1]


class NativePace(unittest.TestCase):
    def run_scheduler(self, extra, *, early=False):
        source = variant((ROOT / "src/kart_pacing.h").read_text(), early=early)
        suite = (ROOT / "bench/test_kart_pacing.cjs").read_text()
        suite = suite.replace("const header = require('node:fs').readFileSync('src/kart_pacing.h', 'utf8');",
                              "const header = require('node:fs').readFileSync(0, 'utf8');")
        subprocess.run(["node", "-e", suite + extra], input=source, text=True, check=True, cwd=ROOT)

    def test_scheduler(self):
        self.run_scheduler("""
const wakes = [];
window.__monoNativeWake = (delay, fn) => {
  assert.ok(delay >= 1 && delay <= 5);
  wakes.push(fn);
  return true;
};
setPace(240, true);
request(sample);
tick(1300);
request(sample);
assert.equal(queue.size, 0);
wakes.shift()();
tick(1304);
assert.equal(calls.at(-1), 1304);
request(sample);
listeners.get('keydown')({isTrusted:true});
assert.equal(queue.size, 1);
const stale = wakes.shift();
tick(1306);
window.__monoNativeWake = () => false;
request(sample);
stale();
assert.equal(queue.size, 1);
tick(1307);
assert.equal(queue.size, 1);
window.__monoNativeWake = (_, fn) => { wakes.push(fn); return true; };
assert.equal(calls.at(-1), 1306);
tick(1311);
request(sample);
pagehide();
wakes.shift()();
assert.equal(queue.size, 1);
tick(1312);
assert.equal(calls.at(-1), 1312);
assert.equal(queue.size, 0);
setPace(240, true);
request(sample);
tick(1400);
window.__monoNativeWake = () => false;
request(sample);
tick(1401);
assert.equal(calls.at(-1), 1400);
tick(1405);
assert.equal(calls.at(-1), 1405);
pagehide();
""")

    def test_early_wake_rechecks_deadline(self):
        self.run_scheduler("""
const wakes = [];
window.__monoNativeWake = (delay, fn) => {
  assert.ok(delay >= 1 && delay <= 4);
  wakes.push(fn);
  return true;
};
setPace(240, true);
request(sample);
tick(1300);
request(sample);
assert.equal(queue.size, 0);
wakes.shift()();
tick(1303);
assert.equal(calls.at(-1), 1300);
tick(1304.2);
assert.equal(calls.at(-1), 1304.2);
clock = 1307;
request(sample);
assert.equal(wakes.length, 0);
tick(1308.5);
assert.equal(calls.at(-1), 1308.5);
pagehide();
""", early=True)

    def test_refuse_unknown_template(self):
        with self.assertRaises(ValueError):
            variant("function schedule() {}")
