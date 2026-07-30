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

const prefixes = [
  { id: 'story', name: '故事线', allow_without_suffix: false },
  { id: 'render-page', name: '效果图页', allow_without_suffix: true },
];
const memory = [
  { prefix_id: 'story', suffix: '客厅', label: '故事线-客厅' },
  { prefix_id: 'story', suffix: '餐厅', label: '故事线-餐厅' },
];
const project = {
  id: 'project-1',
  slides: [
    { number: 2, preview_url: '/preview-2.png' },
    { number: 3, preview_url: '/preview-3.png' },
    { number: 7, preview_url: '/preview-7.png' },
  ],
  page_name_recognition: {
    batch_id: 'batch-1',
    candidate: 0,
    pending: 3,
    groups: [
      {
        group_id: 'group-a', chapter: 'spaces', role: 'story', space: '客厅',
        candidate_label: '故事线-客厅', representative_slide_number: 2,
        slide_numbers: [2, 3], evidence_summary: { titles: ['客厅故事'] },
      },
      {
        group_id: 'group-b', chapter: '', role: '', space: '', candidate_label: '',
        representative_slide_number: 7, slide_numbers: [7], evidence_summary: {},
      },
    ],
  },
};

const helpers = [
  'escapeHtml',
  'splitPageName',
  'pageNameSuffixes',
  'pageNameSuffixOptionsHtml',
  'pageNumberRangeLabel',
  'pageNameRecognitionStatusText',
  'pageNameGroupEditorHtml',
  'pageNameGroupsHtml',
].map(extractFunction).join('\n');

const sandbox = {};
vm.runInNewContext(`${helpers}
this.results = {
  range: pageNumberRangeLabel([7, 2, 3, 5, 5]),
  status: pageNameRecognitionStatusText(${JSON.stringify(project.page_name_recognition)}),
  candidate: pageNameGroupEditorHtml(${JSON.stringify(project.page_name_recognition.groups[0])}, ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  unknown: pageNameGroupEditorHtml(${JSON.stringify(project.page_name_recognition.groups[1])}, ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
  groups: pageNameGroupsHtml(${JSON.stringify(project)}, ${JSON.stringify(prefixes)}, ${JSON.stringify(memory)}),
};`, sandbox);

assert.strictEqual(sandbox.results.range, '第 2-3、5、7 页');
assert.strictEqual(sandbox.results.status, '已分组 2 组，3 页待确认');
assert.match(sandbox.results.groups, /page-name-groups-summary/);
assert.match(sandbox.results.groups, /role="status"/);
assert.match(sandbox.results.groups, /2 组/);
assert.match(sandbox.results.groups, /3 页待确认/);
assert.match(sandbox.results.groups, /待确认页面分组/);
assert.match(sandbox.results.groups, /src="\/preview-2\.png"/);
assert.match(sandbox.results.groups, /alt="第 2 页代表页预览"/);
assert.match(sandbox.results.groups, /第 2-3 页/);
assert.match(sandbox.results.groups, /2 个页面/);
assert.match(sandbox.results.candidate, /故事线-客厅/);
assert.match(sandbox.results.candidate, /空间/);
assert.match(sandbox.results.candidate, /客厅/);
assert.match(sandbox.results.candidate, /页面类型/);
assert.match(sandbox.results.candidate, /page-name-group-prefix-select/);
assert.match(sandbox.results.candidate, /page-name-group-suffix-select/);
assert.match(sandbox.results.candidate, /page-name-group-suffix-input/);
assert.match(sandbox.results.candidate, /value="story" selected/);
assert.match(sandbox.results.candidate, /value="客厅"/);
assert.match(sandbox.results.candidate, /保存整组/);
assert.match(sandbox.results.unknown, /待确认/);
assert.match(sandbox.results.unknown, /选择页面类型/);
for (const html of [sandbox.results.candidate, sandbox.results.unknown, sandbox.results.groups]) {
  const visibleText = html.replace(/<[^>]+>/g, ' ');
  assert.doesNotMatch(visibleText, /XXX|YYY|prefix|suffix/i);
}

const saveSource = extractFunction('savePageNameGroup');
assert.match(saveSource, /\/api\/projects\/\$\{projectId\}\/page-name-groups\/\$\{encodeURIComponent\(groupId\)\}/);
assert.match(saveSource, /expected_batch_id/);
assert.match(saveSource, /buildPageNamePayload/);
assert.match(saveSource, /if \(!response\.ok\) throw new Error/);
assert.match(saveSource, /await loadLibrary\(false\)/);
assert.match(saveSource, /openProject\(projectId\)/);
assert.match(saveSource, /skipped_slide_numbers/);
assert.doesNotMatch(saveSource, /部分|partial/i);

console.log('page recognition group UI contracts passed');
