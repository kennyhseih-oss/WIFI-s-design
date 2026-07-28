const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');
const match = source.match(/function compositionCanExport\s*\([^)]*\)\s*{[\s\S]*?\n}/);
if (!match) {
  throw new Error('compositionCanExport helper was not found');
}
const ratioMatch = source.match(/function compositionPreviewAspectRatio\s*\([^)]*\)\s*{[\s\S]*?\n}/);
if (!ratioMatch) {
  throw new Error('compositionPreviewAspectRatio helper was not found');
}
assert.match(source, /style\.setProperty\("aspect-ratio"/);
assert.match(css, /\.composition-preview-image > img[^\n]*object-fit: contain/);

const sandbox = {};
vm.runInNewContext(`${match[0]}
${ratioMatch[0]}
this.results = [
  compositionCanExport('', [], false),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' }], false),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'] }], true),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg', pending: true }], true),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' }], true, [{ id: 'other' }]),
  compositionCanExport('template', [
    { slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' },
    { slide_number: 21, sources: ['b'], preview_url: '/media/previews/b.jpg' },
    { slide_number: 22, sources: ['c'], preview_url: '/media/previews/c.jpg' },
  ], true),
  compositionPreviewAspectRatio({ perspective: { canvas_aspect_ratio: 1.414213 } }),
  compositionPreviewAspectRatio({}),
];`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.results), [false, false, false, false, false, true, 1.414213, 16 / 9]);
console.log('composition export UI helper tests passed');
