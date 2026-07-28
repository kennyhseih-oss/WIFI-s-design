const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const appSource = fs.readFileSync('web/app.js', 'utf8');
const htmlSource = fs.readFileSync('web/index.html', 'utf8');
const cssSource = fs.readFileSync('web/app.css', 'utf8');

function extractFunction(name) {
  const marker = `function ${name}`;
  const start = appSource.indexOf(marker);
  if (start < 0) throw new Error(`${name} helper was not found`);
  const braceStart = appSource.indexOf('{', start);
  let depth = 0;
  for (let index = braceStart; index < appSource.length; index += 1) {
    if (appSource[index] === '{') depth += 1;
    if (appSource[index] === '}') depth -= 1;
    if (depth === 0) return appSource.slice(start, index + 1);
  }
  throw new Error(`${name} helper was not complete`);
}

const sandbox = {};
vm.runInNewContext(`${extractFunction('taxonomyKeyboardDestinationIndex')}
this.results = [
  taxonomyKeyboardDestinationIndex(0, 'up', 4),
  taxonomyKeyboardDestinationIndex(0, 'down', 4),
  taxonomyKeyboardDestinationIndex(2, 'up', 4),
  taxonomyKeyboardDestinationIndex(3, 'down', 4),
];`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.results), [0, 1, 1, 3]);
assert.match(appSource, /aria-live="polite"/);
assert.match(appSource, /aria-current/);
assert.match(appSource, /activateDialogFocus/);
assert.match(appSource, /taxonomy-type-row[^`]*tabindex="0"/s);
assert.match(appSource, /data-taxonomy-direction="up"/);
assert.match(appSource, /data-taxonomy-direction="down"/);
assert.match(htmlSource, /id="uploadStatus"[^>]*aria-live="polite"/);
assert.match(cssSource, /@media \(prefers-reduced-motion: reduce\)/);
assert.doesNotMatch(cssSource, /transition:\s*\.2s(?:\s|;)/);
assert.doesNotMatch(cssSource, /transition:\s*\.2s ease(?:\s|;)/);

console.log('UI accessibility regression tests passed');
