import assert from "node:assert/strict";
import { DEFAULT_CUSTOM_CONFIG, SCENARIOS, buildCustomScenario, parseCsv, summarizeCargo } from "../src/data.js";

assert.equal(SCENARIOS.length, 3, "expected paper, three-port, and custom scenarios");
assert.equal(SCENARIOS[0].hold.length, 2600, "paper hold length should match P1-C012");
assert.equal(SCENARIOS[0].hold.width, 1400, "paper hold width should match P1-C012");
assert.equal(SCENARIOS[0].hold.height, 800, "paper hold height should match P1-C012");

const rows = parseCsv("id,weight,x\nA,12.5,3\nB,7,4\n");
assert.deepEqual(rows, [
  { id: "A", weight: 12.5, x: 3 },
  { id: "B", weight: 7, x: 4 }
]);

const summary = summarizeCargo([
  { id: "A", length: 2, width: 2, height: 2, weight: 10, x: 0, y: 0, z: 0, port: "P1" },
  { id: "B", length: 2, width: 1, height: 2, weight: 20, x: 2, y: 0, z: 0, port: "P2" }
]);
assert.equal(summary.count, 2);
assert.equal(summary.totalWeight, 30);
assert.equal(summary.loadedVolume, 12);
assert.equal(summary.portCounts.P1, 1);
assert.ok(Math.abs(summary.centerOfGravity.x - 2.3333333333) < 1e-9);

const custom = buildCustomScenario({
  ...DEFAULT_CUSTOM_CONFIG,
  hold: { length: 1200, width: 700, height: 500, maxLoad: 600000 },
  cargoTypes: [
    { typeId: "1", name: "A", quantity: 3, length: 300, width: 200, height: 120, weight: 10000, port: "P1" },
    { typeId: "2", name: "B", quantity: 2, length: 360, width: 240, height: 160, weight: 12000, port: "P2" },
    { typeId: "3", name: "C", quantity: 1, length: 420, width: 260, height: 200, weight: 15000, port: "P3" }
  ]
});
assert.equal(custom.hold.length, 1200);
assert.equal(custom.hold.width, 700);
assert.equal(custom.hold.height, 500);
assert.equal(custom.metrics.total_count, 6);
assert.equal(custom.loadedCargo.length, 6);
assert.deepEqual([...new Set(custom.loadedCargo.map((item) => item.typeId))], ["3", "2", "1"]);
assert.equal(custom.reloading.length, 3);

console.log("data smoke test passed");
