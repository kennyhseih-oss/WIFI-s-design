const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');

function extractFunction(name) {
  const marker = `function ${name}`;
  const start = source.indexOf(marker);
  if (start < 0) throw new Error(`${name} helper was not found`);
  const braceStart = source.indexOf('{', start);
  let depth = 0;
  for (let index = braceStart; index < source.length; index += 1) {
    if (source[index] === '{') depth += 1;
    if (source[index] === '}') depth -= 1;
    if (depth === 0) return source.slice(start, index + 1);
  }
  throw new Error(`${name} helper was not complete`);
}

const scheduled = [];
let cleared = 0;
const sandbox = {
  setTimeout(callback, delay) {
    scheduled.push({ callback, delay });
    return scheduled.length;
  },
  clearTimeout(identifier) {
    cleared += 1;
    scheduled[identifier - 1] = null;
  },
};

vm.runInNewContext(`${extractFunction('debounceAction')}
this.calls = [];
this.debounced = debounceAction((value) => this.calls.push(value), 120);`, sandbox);

sandbox.debounced('first');
sandbox.debounced('latest');
assert.strictEqual(cleared, 1);
assert.deepStrictEqual(Array.from(sandbox.calls), []);
assert.strictEqual(scheduled.filter(Boolean).length, 1);
assert.strictEqual(scheduled.filter(Boolean)[0].delay, 120);
scheduled.filter(Boolean)[0].callback();
assert.deepStrictEqual(Array.from(sandbox.calls), ['latest']);

console.log('performance optimization helper tests passed');
