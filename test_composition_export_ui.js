const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const source = fs.readFileSync('web/app.js', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');
function extractFunction(name) {
  const start = source.indexOf(`function ${name}`);
  if (start < 0) throw new Error(`${name} helper was not found`);
  const bodyStart = source.indexOf('{', start);
  let depth = 0;
  for (let index = bodyStart; index < source.length; index += 1) {
    if (source[index] === '{') depth += 1;
    if (source[index] === '}') depth -= 1;
    if (depth === 0) return source.slice(start, index + 1);
  }
  throw new Error(`${name} helper was not complete`);
}

const sandbox = {};
vm.runInNewContext(`${extractFunction('compositionPreviewIsReady')}
${extractFunction('compositionCanExport')}
this.results = [
  compositionCanExport('', [], false),
  compositionCanExport('template', [{ slide_number: 12, sources: ['a'] }], false),
  compositionCanExport('template', [
    { slide_number: 12, sources: ['a'], preview_url: '/preview/12.jpg' },
    { slide_number: 21, sources: ['b'], preview_url: '/preview/21.jpg' },
    { slide_number: 22, sources: ['c'], preview_url: '/preview/22.jpg' },
  ], true),
];`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.results), [false, false, true]);

const candidateSandbox = {
  compositionIndexedAssets: () => [{
    id: 'bed',
    category: '家具',
    subcategory: '卧室家具',
    object_type: '床',
    style: '现代',
  }],
};
vm.runInNewContext(`${extractFunction('compositionSlotCandidates')}
this.candidates = compositionSlotCandidates(
  { type: '软装方案拼贴-客厅' },
  { required_category: '家具', required_subcategory: '其他家具', required_object_type: '茶几' },
);`, candidateSandbox);

assert.deepStrictEqual(Array.from(candidateSandbox.candidates), []);

const readyPage = {
  slide_number: 12,
  sources: ['chair'],
  slot_assignments: { 10: 'chair' },
  preview_url: '/media/previews/page-12.jpg',
};
const confirmationSandbox = {
  state: {
    compositionTemplateProjectId: 'template',
    compositionPages: [readyPage],
    compositionConfirmed: false,
    compositionPreviewBusy: false,
    compositionPreviewError: '',
  },
  renderCount: 0,
};
confirmationSandbox.renderComposition = () => { confirmationSandbox.renderCount += 1; };
vm.runInNewContext(`${extractFunction('compositionPreviewIsReady')}
${extractFunction('confirmCompositionPreview')}
this.readiness = [
  compositionPreviewIsReady('template', [${JSON.stringify(readyPage)}], false, ''),
  compositionPreviewIsReady('template', [{ slide_number: 12, sources: ['chair'], preview_url: '' }], false, ''),
  compositionPreviewIsReady('template', [${JSON.stringify(readyPage)}], true, ''),
];
this.confirmed = confirmCompositionPreview();`, confirmationSandbox);

assert.deepStrictEqual(Array.from(confirmationSandbox.readiness), [true, false, false]);
assert.strictEqual(confirmationSandbox.confirmed, true);
assert.strictEqual(confirmationSandbox.state.compositionConfirmed, true);
assert.strictEqual(confirmationSandbox.renderCount, 1);

const rejectedSandbox = {
  state: {
    compositionTemplateProjectId: 'template',
    compositionPages: [{ slide_number: 12, sources: ['chair'], preview_url: '' }],
    compositionConfirmed: true,
    compositionPreviewBusy: false,
    compositionPreviewError: '',
  },
  renderCount: 0,
};
rejectedSandbox.renderComposition = () => { rejectedSandbox.renderCount += 1; };
vm.runInNewContext(`${extractFunction('compositionPreviewIsReady')}
${extractFunction('confirmCompositionPreview')}
this.confirmed = confirmCompositionPreview();`, rejectedSandbox);
assert.strictEqual(rejectedSandbox.confirmed, false);
assert.strictEqual(rejectedSandbox.state.compositionConfirmed, false);
assert.strictEqual(rejectedSandbox.renderCount, 1);
assert.match(source, /id="confirmCompositionPreview"/);
assert.match(source, /addEventListener\("click", confirmCompositionPreview\)/);

const removalSandbox = {
  state: {
    compositionPages: [{ id: 'page-1' }, { id: 'page-2' }],
    compositionConfirmed: true,
  },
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

const ratioSandbox = {};
vm.runInNewContext(`${extractFunction('compositionPreviewAspectRatio')}
this.ratios = [
  compositionPreviewAspectRatio({ perspective: { canvas_aspect_ratio: 1.414105 } }),
  compositionPreviewAspectRatio({ perspective: { canvas_aspect_ratio: 0 } }),
  compositionPreviewAspectRatio({}),
];`, ratioSandbox);
assert.deepStrictEqual(Array.from(ratioSandbox.ratios), [1.414105, 16 / 9, 16 / 9]);
assert.match(source, /--composition-preview-aspect:\$\{compositionPreviewAspectRatio\(page\)\}/);
assert.match(css, /aspect-ratio:\s*var\(--composition-preview-aspect,\s*16\s*\/\s*9\)/);
assert.match(css, /\.composition-preview-image\s*>\s*img\s*{[^}]*object-fit:\s*contain/);
console.log('composition export UI helper tests passed');
