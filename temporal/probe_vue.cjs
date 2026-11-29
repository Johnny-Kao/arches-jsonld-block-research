// Execute the actual date-only construction fragment from the pinned editor.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const src = fs.readFileSync("arches/extensions/vue_components/src/arches_vue_components/widgets/DatePickerWidget/components/DatePickerWidgetEditor.vue", "utf8");
const fragment = src.match(/const incomingDate = new Date\(nodeValue\);[\s\S]*?\n\}\);/);
assert.ok(fragment, "Could not locate editor date-only branch");
const fn = new Function("nodeValue", fragment[0].slice(0, -4));
const rows = [];
for (const input of ["0001-01-01", "0099-12-31", "0100-01-01", "1850-06-01", "2024-02-29"]) {
  const expected = input.split("-").map(Number);
  const d = fn(input);
  const actual = [d.getFullYear(), d.getMonth() + 1, d.getDate()];
  rows.push({input, expected, actual, pass: JSON.stringify(expected) === JSON.stringify(actual)});
}
console.log(JSON.stringify({id:"AR-15",tz:process.env.TZ,rows},null,2));
const expectedPass = ["AR-15", "combined"].includes(process.env.VARIANT);
assert.equal(rows.every(x => x.pass), expectedPass);
assert.ok(rows.slice(2).every(x => x.pass), "modern/100+ controls changed");
