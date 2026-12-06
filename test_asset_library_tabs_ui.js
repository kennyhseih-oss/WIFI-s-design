const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync('web/index.html', 'utf8');
const appSource = fs.readFileSync('web/app.js', 'utf8');

function extractFunction(name) {
  const marker = `function ${name}`;
  const start = appSource.indexOf(marker);
  if (start < 0) throw new Error(`${name} not found`);
  const braceStart = appSource.indexOf('{', start);
  let depth = 0;
  for (let i = braceStart; i < appSource.length; i += 1) {
    if (appSource[i] === '{') depth += 1;
    if (appSource[i] === '}') depth -= 1;
    if (depth === 0) return appSource.slice(start, i + 1);
  }
  throw new Error(`${name} incomplete`);
}

assert.match(html, /id="assetTabs"[^>]*role="tablist"/);
assert.match(html, /data-asset-tab="pending"/);
assert.match(html, /data-asset-tab="classified"/);
assert.match(html, /data-asset-tab="excluded"/);
assert.match(html, /id="objectTypeFilter"/);

const sandbox = {
  isReviewPending: (asset) => asset.review_state === 'pending',
  classificationView: (asset) => asset,
  OBJECT_TYPES: { '家具': ['单人沙发', '茶几'], '灯具': ['吊灯'] },
};
vm.runInNewContext(`
${extractFunction('assetTabBucket')}
${extractFunction('objectTypeOptionsForFilter')}
${extractFunction('assetDownloadFilename')}
this.buckets = [
  assetTabBucket({ category: '待确认', excluded: false }),
  assetTabBucket({ category: '家具', excluded: false }),
  assetTabBucket({ category: '家具', excluded: true }),
  assetTabBucket({ category: '家具', excluded: false, review_state: 'pending' }),
];
this.optsFurniture = objectTypeOptionsForFilter('家具');
this.optsAll = objectTypeOptionsForFilter('all');
this.filename = assetDownloadFilename({ style: '法式', category: '家具', object_type: '单人沙发', source_page: 12, filename: 'abc.png' });
`, sandbox);

assert.deepStrictEqual(Array.from(sandbox.buckets), ['pending', 'classified', 'excluded', 'pending']);
assert.deepStrictEqual(Array.from(sandbox.optsFurniture), ['单人沙发', '茶几']);
assert.deepStrictEqual(Array.from(sandbox.optsAll), ['单人沙发', '茶几', '吊灯']);
assert.strictEqual(sandbox.filename, '法式_家具_单人沙发_p12.png');

console.log('asset library tabs & filter UI tests passed');
