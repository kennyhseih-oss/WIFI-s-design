const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const match = source.match(/function compositionCanExport\s*\([^)]*\)\s*{[\s\S]*?\n}/);
if (!match) {
  throw new Error('compositionCanExport helper was not found');
}

const sandbox = {};
vm.runInNewContext(`${match[0]}
this.results = [
  compositionCanExport('', [], false),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'] }], false),
  compositionCanExport('template', [
    { slide_number: 12, sources: ['a'] },
    { slide_number: 21, sources: ['b'] },
    { slide_number: 22, sources: ['c'] },
  ], true),
];`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.results), [false, false, true]);
console.log('composition export UI helper tests passed');
