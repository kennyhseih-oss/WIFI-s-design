const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const match = source.match(/function taxonomyDropDestinationIndex\s*\([^)]*\)\s*{[\s\S]*?\n}/);
if (!match) {
  throw new Error('taxonomyDropDestinationIndex helper was not found');
}

const sandbox = {};
vm.runInNewContext(`${match[0]}\nthis.results = [taxonomyDropDestinationIndex(0, 1), taxonomyDropDestinationIndex(3, 1), taxonomyDropDestinationIndex(2, 2)];`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.results), [1, 1, 2]);
console.log('taxonomy drag helper tests passed');
