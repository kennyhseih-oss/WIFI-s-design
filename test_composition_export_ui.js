const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');

function extractFunction(name) {
  const start = source.indexOf(`function ${name}`);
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

assert.match(source, /style\.setProperty\("aspect-ratio"/);
assert.match(css, /\.composition-preview-image > img[^\n]*object-fit: contain/);
assert.match(css, /aspect-ratio:\s*var\(--composition-preview-aspect,\s*16\s*\/\s*9\)/);

const sandbox = {};
vm.runInNewContext(`${extractFunction('compositionPreviewIsReady')}
${extractFunction('compositionCanExport')}
${extractFunction('compositionPreviewAspectRatio')}
this.results = [
  compositionCanExport('', [], false, []),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' }], false, [{ id: 'a' }]),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' }], true, [{ id: 'a' }]),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg', pending: true }], true, [{ id: 'a' }]),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' }], true, [{ id: 'other' }]),
  compositionCanExport('template', [
    { slide_number: 12, sources: ['a'], preview_url: '/media/previews/a.jpg' },
    { slide_number: 21, sources: ['b'], preview_url: '/media/previews/b.jpg' },
  ], true, [{ id: 'a' }, { id: 'b' }]),
  compositionPreviewAspectRatio({ perspective: { canvas_aspect_ratio: 1.414213 } }),
  compositionPreviewAspectRatio({ perspective: { canvas_aspect_ratio: 0.1 } }),
  compositionPreviewAspectRatio({}),
];`, sandbox);
assert.deepStrictEqual(Array.from(sandbox.results), [false, false, true, false, false, true, 1.414213, 16 / 9, 16 / 9]);

const candidateSandbox = {
  compositionIndexedAssets: () => [{ id: 'bed', category: '家具', subcategory: '卧室家具', object_type: '床', style: '现代' }],
};
vm.runInNewContext(`${extractFunction('compositionSlotCandidates')}
this.candidates = compositionSlotCandidates(
  { type: '软装方案拼贴-客厅' },
  { required_category: '家具', required_subcategory: '其他家具', required_object_type: '茶几' },
);`, candidateSandbox);
assert.deepStrictEqual(Array.from(candidateSandbox.candidates), []);

const readyPage = { slide_number: 12, sources: ['chair'], slot_assignments: { 10: 'chair' }, preview_url: '/media/previews/page-12.jpg' };
const confirmationSandbox = {
  state: { compositionTemplateProjectId: 'template', compositionPages: [readyPage], compositionConfirmed: false, compositionPreviewBusy: false, compositionPreviewError: '' },
  renderCount: 0,
};
confirmationSandbox.renderComposition = () => { confirmationSandbox.renderCount += 1; };
vm.runInNewContext(`${extractFunction('compositionPreviewIsReady')}
${extractFunction('confirmCompositionPreview')}
this.readiness = [
  compositionPreviewIsReady('template', [${JSON.stringify(readyPage)}], false, ''),
  compositionPreviewIsReady('template', [{ slide_number: 12, sources: ['chair'], preview_url: '' }], false, ''),
];
this.confirmed = confirmCompositionPreview();`, confirmationSandbox);
assert.deepStrictEqual(Array.from(confirmationSandbox.readiness), [true, false]);
assert.strictEqual(confirmationSandbox.confirmed, true);
assert.strictEqual(confirmationSandbox.state.compositionConfirmed, true);
assert.strictEqual(confirmationSandbox.renderCount, 1);

const removalSandbox = {
  state: { compositionPages: [{ id: 'page-1' }, { id: 'page-2' }], compositionConfirmed: true },
  renderCount: 0,
  persistCount: 0,
};
removalSandbox.renderComposition = () => { removalSandbox.renderCount += 1; };
removalSandbox.persistComposition = () => { removalSandbox.persistCount += 1; };
vm.runInNewContext(`${extractFunction('removeCompositionPage')}
removeCompositionPage('page-1');`, removalSandbox);
assert.deepStrictEqual(Array.from(removalSandbox.state.compositionPages, (page) => page.id), ['page-2']);
assert.strictEqual(removalSandbox.state.compositionConfirmed, false);
assert.strictEqual(removalSandbox.renderCount, 1);
assert.strictEqual(removalSandbox.persistCount, 1);

console.log('composition export UI helper tests passed');
