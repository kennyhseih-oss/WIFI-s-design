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

const patchSlidePageNameSource = extractFunction('patchSlidePageName');
const recognizeProjectPageNamesSource = extractFunction('recognizeProjectPageNames');
const openProjectSource = extractFunction('openProject');
const helpers = [
  'escapeHtml',
  'splitPageName',
  'buildPageNamePayload',
  'pageNameStatus',
  'pageNameSuffixes',
  'pageNameSuffixOptionsHtml',
  'pageNameEditorHtml',
  'pageNameControlsHtml',
  'togglePageNameEditor',
  'pagePrefixManagerHtml',
].map(extractFunction).join('\n');

const prefixes = [
  { id: 'story', name: '故事线', allow_without_suffix: false },
  { id: 'render-page', name: '效果图页', allow_without_suffix: true },
];
const memory = [
  { id: 'old:1', prefix_id: 'story', suffix: '空间定位', label: '故事线-空间定位' },
  { id: 'old:2', prefix_id: 'story', suffix: '客厅', label: '故事线-客厅' },
  { id: 'old:3', label: '故事线-空间定位' },
  { id: 'old:4', prefix_id: 'render-page', suffix: '', label: '效果图页' },
];
const sandbox = {};
vm.runInNewContext(`${helpers}
this.results = {
  story: splitPageName('故事线-空间定位', ${JSON.stringify(prefixes)}),
  render: splitPageName('效果图页', ${JSON.stringify(prefixes)}),
  payload: buildPageNamePayload('story', '空间定位', ${JSON.stringify(prefixes)}),
  candidateStatus: pageNameStatus({ classification: { label: '待确认' }, classification_candidate: { label: '故事线-空间定位' } }),
  suffixes: pageNameSuffixes('story', ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  suffixOptions: pageNameSuffixOptionsHtml('story', '客厅', ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  editorHtml: pageNameEditorHtml({ classification: { label: '故事线-空间定位' }, manual_classification: true }, ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  fixedEditorHtml: pageNameEditorHtml({ classification: { label: '效果图页' }, manual_classification: true }, ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  controlsHtml: pageNameControlsHtml(
    { id: 'project' },
    { number: 3, classification: { label: '待确认', confidence: 0 }, classification_candidate: { label: '故事线-空间定位', confidence: 0.88, reason: '页面标题包含“空间定位”' } },
    ${JSON.stringify(prefixes)},
    ${JSON.stringify(memory)}
  ),
  manualControlsHtml: pageNameControlsHtml(
    { id: 'project' },
    { number: 4, manual_classification: true, classification: { label: '故事线-客厅', confidence: 1 }, classification_candidate: { label: '故事线-空间定位', confidence: 0.88 } },
    ${JSON.stringify(prefixes)},
    ${JSON.stringify(memory)}
  ),
  toggleResult: (() => {
    const select = { focusCount: 0, focus() { this.focusCount += 1; } };
    const editor = { hidden: true, querySelector() { return select; } };
    const button = {
      attributes: {},
      closest() { return { querySelector() { return editor; } }; },
      setAttribute(name, value) { this.attributes[name] = value; },
    };
    togglePageNameEditor(button);
    const opened = { hidden: editor.hidden, expanded: button.attributes['aria-expanded'] };
    togglePageNameEditor(button);
    return {
      openedHidden: opened.hidden,
      openedExpanded: opened.expanded,
      closedHidden: editor.hidden,
      closedExpanded: button.attributes['aria-expanded'],
      focusCount: select.focusCount,
    };
  })(),
  managerHtml: pagePrefixManagerHtml(${JSON.stringify(prefixes)}),
};`, sandbox);

const plain = (value) => JSON.parse(JSON.stringify(value));
assert.deepStrictEqual(plain(sandbox.results.story), { prefixId: 'story', suffix: '空间定位', exception: false });
assert.deepStrictEqual(plain(sandbox.results.render), { prefixId: 'render-page', suffix: '', exception: true });
assert.deepStrictEqual(plain(sandbox.results.payload), { prefix_id: 'story', suffix: '空间定位' });
assert.strictEqual(sandbox.results.candidateStatus, '待确认');
assert.deepStrictEqual([...plain(sandbox.results.suffixes)].sort(), ['空间定位', '客厅'].sort());
assert.match(sandbox.results.suffixOptions, /value="客厅" selected/);
assert.match(sandbox.results.suffixOptions, /空间定位/);
assert.match(sandbox.results.editorHtml, /page-name-prefix-select/);
assert.match(sandbox.results.editorHtml, /page-name-suffix-select/);
assert.match(sandbox.results.editorHtml, /page-name-create-row/);
assert.match(sandbox.results.editorHtml, /value="story" selected/);
assert.match(sandbox.results.editorHtml, /value="空间定位"/);
assert.match(sandbox.results.editorHtml, /效果图页/);
assert.match(sandbox.results.editorHtml, /选择页面类型/);
assert.match(sandbox.results.editorHtml, /选择已有细节类型/);
assert.match(sandbox.results.editorHtml, /新建或编辑细节类型/);
assert.doesNotMatch(sandbox.results.editorHtml, /XXX|YYY/);
assert.match(sandbox.results.editorHtml, /保存分类/);
assert.doesNotMatch(sandbox.results.editorHtml, /\shidden(?:[\s>])/);
assert.match(sandbox.results.fixedEditorHtml, /page-name-suffix-select[^>]*hidden/);
assert.match(sandbox.results.fixedEditorHtml, /page-name-suffix-input[^>]*hidden/);
assert.match(sandbox.results.controlsHtml, /classification-pill[^>]*>待确认/);
assert.match(sandbox.results.controlsHtml, /page-name-suffix-input[^>]*value="空间定位"/);
assert.doesNotMatch(sandbox.results.controlsHtml, /编辑分类/);
assert.doesNotMatch(sandbox.results.controlsHtml, /page-name-editor[^>]*\shidden(?:[\s>])/);
assert.match(sandbox.results.manualControlsHtml, /page-name-suffix-input[^>]*value="客厅"/);
assert.doesNotMatch(sandbox.results.manualControlsHtml, /value="空间定位"[^>]*page-name-suffix-input/);
assert.match(sandbox.results.manualControlsHtml, /编辑分类/);
assert.match(sandbox.results.manualControlsHtml, /aria-expanded="false"/);
assert.match(sandbox.results.manualControlsHtml, /page-name-editor[^>]*\shidden(?:[\s>])/);
assert.doesNotMatch(sandbox.results.controlsHtml, /编辑名称|通过|驳回|取消|待审核|page-name-candidate/);
assert.deepStrictEqual(plain(sandbox.results.toggleResult), {
  openedHidden: false,
  openedExpanded: 'true',
  closedHidden: true,
  closedExpanded: 'false',
  focusCount: 1,
});
assert.match(sandbox.results.managerHtml, /管理页面类型/);
assert.match(sandbox.results.managerHtml, /新增页面类型/);
assert.match(sandbox.results.managerHtml, /保存修改/);
assert.match(sandbox.results.managerHtml, /同步更新已有页面/);
assert.doesNotMatch(sandbox.results.managerHtml, /管理 XXX|新增 XXX|已有的 XXX/);
assert.doesNotMatch(sandbox.results.managerHtml, /XXX|YYY/);
assert.doesNotMatch(sandbox.results.managerHtml, />删除</);
assert.doesNotMatch(sandbox.results.editorHtml, /选择 XXX|已有 YYY|新建或编辑 YYY/);
assert.doesNotMatch(source, /XXX|YYY/);
assert.doesNotMatch(openProjectSource, /class="slide-edit"/);
assert.doesNotMatch(openProjectSource, /查看页面与图片/);
assert.match(openProjectSource, /data-slide-preview/);
assert.match(source, /\$\$\(\s*["']\[data-slide-preview\]["']\s*\)/);
assert.match(source, /openSlideEditor\(preview\.dataset\.project, Number\(preview\.dataset\.slide\)\)/);
assert.match(patchSlidePageNameSource, /await loadLibrary\(false\);[\s\S]*openProject\(projectId\)/);
assert.doesNotMatch(patchSlidePageNameSource, /openProject\(projectId\);[\s\S]*loadLibrary\(false\)/);
assert.match(source, /id="recognizePageNames"/);
assert.match(source, /识别页面类型/);
assert.match(source, /正在识别页面类型/);
assert.match(source, /识别完成/);
assert.match(source, /识别失败，重试/);
assert.match(recognizeProjectPageNamesSource, /\/api\/projects\/\$\{projectId\}\/page-name-recognition/);
assert.match(recognizeProjectPageNamesSource, /method:\s*"POST"/);
assert.match(recognizeProjectPageNamesSource, /正在识别页面类型/);
assert.match(recognizeProjectPageNamesSource, /state\.pageNameRecognition\.projectId === projectId/);
assert.match(recognizeProjectPageNamesSource, /await loadLibrary\(false\);[\s\S]*openProject\(projectId\)/);
assert.doesNotMatch(recognizeProjectPageNamesSource, /\/recognize\/(?:local|cloud)|storage_mode|storageMode/);

const invalidSandbox = {};
assert.throws(
  () => vm.runInNewContext(`${helpers}\nbuildPageNamePayload('missing', '空间定位', ${JSON.stringify(prefixes)});`, invalidSandbox),
  /页面类型/
);

console.log('page naming UI helper tests passed');
