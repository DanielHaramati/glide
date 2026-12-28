// The iPhone's gestures.js, tried without a phone. Run by tests/test_web.py.
import assert from "node:assert/strict"; import { readFileSync } from "node:fs";
const { Gestures } = await import("data:text/javascript," + encodeURIComponent(readFileSync(new URL("../web/gestures.js", import.meta.url), "utf8")));
function make(pointer = false) { const did = [], out = new Proxy({}, { get: (_, n) => (...a) => did.push([n, ...a]) }), g = new Gestures(out, 8); g.pointer = pointer; g.did = did; g.names = () => [...new Set(did.map(d => d[0]))].join(); return g; }
let g = make(); g.down(10, 10, 0); g.up(80); assert.deepEqual(g.did, [["tap", 10, 10, false]]); g.down(14, 12, 200); g.up(260); assert.deepEqual(g.did[1], ["tap", 10, 10, false]);        // a double click on one spot
g = make(); g.down(10, 10, 0); g.hold(385); g.up(500); assert.deepEqual(g.did, [["held"], ["tap", 10, 10, true]]);
g = make(); g.down(10, 10, 0); g.hold(385); g.move(40, 10, 400); g.move(60, 10, 420); g.up(450); assert.equal(g.names(), "held,grab,drag,drop"); assert.deepEqual(g.did[1], ["grab", 10, 10]);
g = make(); g.down(10, 10, 0); g.move(10, 40, 50); g.move(10, 60, 60); g.up(90); assert.equal(g.names(), "slide");
g = make(true); g.down(10, 10, 0); g.up(50); g.down(200, 200, 150); g.move(240, 200, 180); g.up(220); assert.equal(g.names(), "tap,grab,drag,drop");
g = make(); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.lift(90); g.up(120); assert.deepEqual(g.did, [["tap", 150, 100, true]]);
g = make(); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.move2(80, 100, 220, 100); g.move2(50, 100, 250, 100); g.lift(300); g.up(310); assert.equal(g.names(), "pinch"); assert.ok(g.did[0][5] > 1.4);
g = make(); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.move2(100, 130, 200, 130); g.move2(100, 160, 200, 160); g.lift(300); g.up(310); assert.deepEqual(g.did, [["scroll", 150, 160, 0, 30]]);
