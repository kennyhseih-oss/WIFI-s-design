# Mur Design Workbench UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the approved workflow-oriented Mur Design workbench across shell, page review, asset library, composition delivery, accessibility, and responsive layouts without changing recognition, persistence, or export business rules.

**Architecture:** Keep the existing single-page application and four `data-view` workspaces. Phase 1 changes the static shell and CSS system without touching `web/app.js`; Phase 2 starts only after Task 20 hands over the page-classification presentation fields, then adds pure UI helpers and filtering; Phase 3 reorganizes existing asset/composition presentation around their current data and gate helpers; Phase 4 validates accessibility and real responsive behavior. `web/app.js` remains one file because that is the established repository pattern, but new behavior is isolated in small pure helpers that existing Node tests can extract.

**Tech Stack:** Vanilla HTML/CSS/JavaScript, Node.js built-in `assert`/`vm`, Python `unittest`, existing Python/Pillow runtime for one-time image optimization, in-app browser or Playwright for visual verification. No new dependency.

---

## Preconditions And Stop Conditions

- Do not execute this plan until 00 confirms that `task/80-ui-ux` has been aligned to the current `main` with history preserved.
- Do not run `rebase`, `reset`, force-push, merge, or modify another task's planning files.
- Before Phase 2, Task 20 must have finished its current `web/app.js` work and explicitly released the file. If the handoff or page-state fields are unclear, stop and return to 00.
- Never write to `workspace_data/**`, invoke recognition, save/delete classifications, export PPT, migrate data, or add packages during UI verification.
- If baseline tests fail after 00's alignment, stop. Do not absorb unrelated failures into Task 80.
- If `main` advances, the working tree is unexpectedly dirty, or `web/app.js` has concurrent edits, stop and route to 00.

Use the bundled runtimes in every command:

```powershell
$node = 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
$python = 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
```

## File Map

| File | Responsibility |
| --- | --- |
| `web/index.html` | Global shell semantics, upload disclosure, task status container, desktop/mobile navigation, asset filter hierarchy |
| `web/app.css` | Single token layer, bronze texture treatment, component states, desktop/tablet/mobile layout, focus and reduced motion |
| `web/app.js` | Presentation-only helpers, pending filter state, navigation/status synchronization, explicit asset grouping, composition delivery display |
| `web/assets/bronze-texture-background.webp` | Optimized web derivative of the approved stable PNG; never the I-drive path itself |
| `test_workbench_shell_ui.js` | Static shell, token, texture, responsive, touch-target, and state-color contracts |
| `test_page_classification_workflow_ui.js` | Pure page-presentation, pending-count, and pending-only filter helpers; owned by Task 80 |
| `test_asset_workbench_ui.js` | Explicit asset grouping and bulk-toolbar presentation helpers |
| `test_composition_export_ui.js` | Existing delivery gate tests plus the new pure delivery-state helper |
| `test_ui_accessibility.js` | Existing focus/keyboard/live-region/reduced-motion regression checks |
| `test_responsive_workbench_ui.js` | Static mobile navigation, safe-area, 44px target, overflow-prevention contracts |
| `.planning/80-ui-ux/*` | Task 80 execution evidence, errors, screenshots, and boundary audit only |

## Phase 1: Design Tokens And Workbench Shell

### Task 1: Freeze The Approved Shell Contract

**Files:**
- Create: `test_workbench_shell_ui.js`
- Read only: `web/index.html`
- Read only: `web/app.css`

- [ ] **Step 1: Create the failing shell contract test**

Create `test_workbench_shell_ui.js` with this complete content:

```javascript
const assert = require('assert');
const fs = require('fs');

const html = fs.readFileSync('web/index.html', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');

assert.strictEqual((css.match(/^:root\s*\{/gm) || []).length, 1, 'design tokens must have one source');
for (const token of [
  '--canvas', '--chrome', '--surface', '--surface-raised', '--line',
  '--text-primary', '--text-secondary', '--accent', '--success',
  '--pending', '--pending-surface', '--danger', '--info',
]) assert.match(css, new RegExp(`${token.replace('--', '--')}\\s*:`));

assert.match(html, /id="uploadDisclosure"/);
assert.match(html, /id="taskStatusBar"[^>]*aria-label="当前任务状态"/);
assert.match(html, /id="pendingPageTask"[^>]*aria-pressed="false"/);
assert.match(html, /class="mobile-task-nav"[^>]*aria-label="移动工作区导航"/);
assert.match(css, /url\("\/static\/assets\/bronze-texture-background\.webp"\)/);
assert.match(css, /\.topbar::before/);
assert.match(css, /\.sidebar::before/);
assert.doesNotMatch(css, /body[^\{]*\{[^\}]*bronze-texture-background/s);
assert.match(css, /@media \(max-width:\s*719px\)/);
assert.match(css, /min-height:\s*44px/);

console.log('workbench shell UI contracts passed');
```

- [ ] **Step 2: Run the test and verify RED**

Run:

```powershell
& $node test_workbench_shell_ui.js
```

Expected: FAIL on the duplicate `:root` count or missing `--canvas`; this proves the test observes the current design-system gap.

- [ ] **Step 3: Record RED evidence**

Append the failing assertion and command to `.planning/80-ui-ux/progress.md`. Do not modify `web/` in this step.

### Task 2: Add The Optimized Bronze Texture And Single Token Layer

**Files:**
- Create: `web/assets/bronze-texture-background.webp`
- Modify: `web/app.css:1-14`
- Modify: `web/app.css:443-452` by removing the second `:root`
- Test: `test_workbench_shell_ui.js`

- [ ] **Step 1: Verify the approved source before conversion**

Run:

```powershell
$source = 'I:\Codex镜像\codex临时文件\mur-design-ui-assets\20260730\bronze-texture-background.png'
(Get-FileHash -Algorithm SHA256 $source).Hash
```

Expected: `C6F745B75A282B0E034BD9284B8DFA7FBC932DC57E0A4EE29B8CDCF15BF77F6A`. If it differs, stop and notify 00.

- [ ] **Step 2: Generate the web derivative with the existing Pillow runtime**

Run:

```powershell
New-Item -ItemType Directory -Force web/assets | Out-Null
@'
from pathlib import Path
from PIL import Image

source = Path(r'I:\Codex镜像\codex临时文件\mur-design-ui-assets\20260730\bronze-texture-background.png')
target = Path('web/assets/bronze-texture-background.webp')
with Image.open(source) as image:
    image = image.convert('RGB')
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    image.save(target, 'WEBP', quality=78, method=6)
print(target, target.stat().st_size)
'@ | & $python -
```

Expected: the file exists, is smaller than 1,022,903 bytes, and has no dimension above 1600px.

- [ ] **Step 3: Replace both legacy token blocks with one approved token block**

At the top of `web/app.css`, use this token source and remove the later `:root` override entirely:

```css
:root {
  color-scheme: dark;
  --canvas: #1f211f;
  --chrome: #171917;
  --surface: #292b28;
  --surface-raised: #30322f;
  --line: #474943;
  --text-primary: #f0ede5;
  --text-secondary: #aaa79d;
  --accent: #d18a61;
  --accent-strong: #e3a17d;
  --success: #86ad8d;
  --pending: #f0c96f;
  --pending-surface: #3b321f;
  --danger: #d77c6b;
  --info: #8fafcc;
  --shadow: 0 18px 45px rgba(0, 0, 0, .18);
  --radius-control: 6px;
  --radius-card: 8px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-6: 24px;
  --space-8: 32px;
}
```

Mechanically map old variables: `--ink` to `--text-primary`, `--muted` to `--text-secondary`, `--panel` to `--surface-raised`, `--soft` to `--surface`, `--accent-dark` to `--accent-strong`, and `--green` to `--success`. Set `body { color: var(--text-primary); background: var(--canvas); }`. Preserve component-specific fixed colors until their state task changes them.

- [ ] **Step 4: Add the localized texture treatment**

Add this complete treatment after the topbar/sidebar layout rules:

```css
.topbar { position: relative; isolation: isolate; }
.sidebar { isolation: isolate; }

.topbar::before,
.sidebar::before {
  position: absolute;
  z-index: -1;
  content: "";
  pointer-events: none;
  background-image:
    linear-gradient(rgba(23, 25, 23, .90), rgba(23, 25, 23, .96)),
    url("/static/assets/bronze-texture-background.webp");
  background-repeat: no-repeat;
  background-size: cover;
}

.topbar::before {
  inset: 0 auto 0 0;
  width: min(520px, 48vw);
  background-position: 38% 28%;
}

.sidebar::before {
  inset: 0 0 auto 0;
  height: 200px;
  background-position: 22% 34%;
  -webkit-mask-image: linear-gradient(to bottom, #000 0 62%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0 62%, transparent 100%);
}
```

The effective texture visibility stays within the approved 6%-12% range because the neutral overlay is 90%-96%. Do not put the texture on `body`, `.content-area`, cards, forms, or image regions.

- [ ] **Step 5: Run the focused test**

Run `& $node test_workbench_shell_ui.js`.

Expected: it may still fail on shell elements not added until Task 3, but it must no longer fail on duplicate tokens, token names, or texture URL.

- [ ] **Step 6: Commit the token and asset unit**

```powershell
git add web/app.css web/assets/bronze-texture-background.webp test_workbench_shell_ui.js .planning/80-ui-ux
git commit -m "style: establish Mur Design workbench tokens"
```

### Task 3: Build The Desktop And Mobile Shell Without JavaScript Changes

**Files:**
- Modify: `web/index.html:9-137`
- Modify: `web/app.css:19-69`
- Modify: `web/app.css` responsive blocks near the current 930px/650px rules
- Test: `test_workbench_shell_ui.js`
- Test: `test_ui_accessibility.js`

- [ ] **Step 1: Convert the upload panel into a native disclosure**

Replace the current `.upload-panel` section with this complete disclosure while preserving the form IDs consumed by `web/app.js`:

```html
<details id="uploadDisclosure" class="upload-disclosure">
  <summary><span aria-hidden="true">＋</span><span>导入新方案</span></summary>
  <section class="upload-panel" aria-labelledby="uploadPanelTitle">
    <div class="section-kicker">方案储存</div>
    <h1 id="uploadPanelTitle">储存新方案</h1>
    <p>支持 PPTX、PPTM 和 PDF，原文件与提取内容保存在本机。</p>
    <label class="field-label" for="styleInput">方案风格</label>
    <input id="styleInput" class="text-input" type="text" placeholder="例如：法式、现代、侘寂" autocomplete="off">
    <label class="drop-zone" for="fileInput" id="dropZone">
      <span class="drop-icon">＋</span>
      <strong>选择方案文件</strong>
      <span>也可以把文件拖到这里</span>
      <input id="fileInput" type="file" accept=".pptx,.pptm,.pdf">
    </label>
    <div id="selectedFile" class="selected-file hidden"></div>
    <button id="uploadButton" class="primary-button" type="button" disabled>储存方案</button>
    <div id="uploadStatus" class="upload-status" role="status" aria-live="polite" aria-atomic="true"></div>
  </section>
</details>
```

- [ ] **Step 2: Add the task status bar above the current statistics**

Insert after `.content-heading`:

```html
<section id="taskStatusBar" class="task-status-bar" aria-label="当前任务状态">
  <button id="pendingPageTask" class="task-status-item is-pending" type="button" aria-pressed="false" disabled>
    <span>待确认页面</span><strong id="pendingPageCount">0</strong>
  </button>
  <div class="task-status-item"><span>待处理图片</span><strong id="pendingAssetCount">0</strong></div>
  <div id="deliveryTaskStatus" class="task-status-item"><span>交付状态</span><strong>未开始</strong></div>
</section>
```

Keep the existing `.stat-grid`, but reduce its visual weight in CSS rather than changing its IDs or JS updates.

- [ ] **Step 3: Add a mobile navigation that reuses the existing view contract**

Insert just before `</main>`:

```html
<nav class="mobile-task-nav" aria-label="移动工作区导航">
  <button class="nav-item active" type="button" data-view="overview" aria-current="page"><span aria-hidden="true">◈</span><span>方案</span></button>
  <button class="nav-item" type="button" data-view="assets"><span aria-hidden="true">▦</span><span>图片</span></button>
  <button class="nav-item" type="button" data-view="styles"><span aria-hidden="true">◌</span><span>风格</span></button>
  <button class="nav-item" type="button" data-view="composition"><span aria-hidden="true">＋</span><span>制作</span></button>
</nav>
```

No new JS is required because `switchView()` and the existing `.nav-item` binding already synchronize every matching control.

- [ ] **Step 4: Implement desktop/tablet/mobile shell rules**

Use these non-negotiable rules while integrating with existing selectors:

```css
.mobile-task-nav { display: none; }
.workspace { grid-template-columns: 264px minmax(0, 1fr); }
.upload-disclosure > summary { min-height: 40px; }
.task-status-bar { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }

@media (max-width: 1179px) {
  .workspace { grid-template-columns: 1fr; }
  .sidebar { position: relative; height: auto; }
}

@media (max-width: 719px) {
  .topbar { height: 60px; padding: 0 16px; }
  .sidebar { padding: 12px 16px; }
  .upload-disclosure:not([open]) .upload-panel { display: none; }
  .side-nav, .sidebar-note { display: none; }
  .content-area { padding: 20px 16px calc(80px + env(safe-area-inset-bottom)); }
  .task-status-bar { display: flex; overflow-x: auto; scroll-snap-type: x proximity; }
  .task-status-item { min-width: 148px; min-height: 44px; scroll-snap-align: start; }
  .mobile-task-nav {
    position: fixed;
    z-index: 30;
    inset: auto 0 0;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    padding-bottom: env(safe-area-inset-bottom);
    background: var(--chrome);
    border-top: 1px solid var(--line);
  }
  .mobile-task-nav .nav-item { min-height: 56px; justify-content: center; }
  button, input, select, summary { min-height: 44px; }
}
```

- [ ] **Step 5: Run GREEN tests**

```powershell
& $node test_workbench_shell_ui.js
& $node test_ui_accessibility.js
```

Expected: both print their pass messages.

- [ ] **Step 6: Commit the shell unit**

```powershell
git add web/index.html web/app.css test_workbench_shell_ui.js
git commit -m "feat: reshape the workflow-oriented workbench shell"
```

## Phase 2: Page Classification Presentation And Pending Flow

### Task 4: Enforce The Task 20 Handoff Gate

**Files:**
- Read only: `handoff.md`
- Read only: `web/app.js`
- Read only: `test_page_naming_ui.js`
- Modify: `.planning/80-ui-ux/findings.md`

- [ ] **Step 1: Confirm exclusive ownership**

Run:

```powershell
git status --short
git log --oneline --decorate -8
rg -n "pageNameStatus|manual_classification|classification_candidate|classification.*source|pending.*page" web/app.js test_page_naming_ui.js handoff.md
```

Expected: a clean tree, a recorded Task 20 handoff, and no concurrent owner of `web/app.js`. If any condition is absent, stop and notify 00.

- [ ] **Step 2: Run Task 20's unchanged page naming test**

Run `& $node test_page_naming_ui.js`.

Expected: `page naming UI helper tests passed`. Do not edit this file for Task 80 assertions.

- [ ] **Step 3: Record the actual released field mapping**

Append the exact saved/pending/manual source fields observed after alignment to `.planning/80-ui-ux/findings.md`. This is a record of existing code, not a request to change the API.

### Task 5: Add Pure Page Presentation Helpers With TDD

**Files:**
- Create: `test_page_classification_workflow_ui.js`
- Modify: `web/app.js` near `pageNameStatus()` and `pageNameControlsHtml()`
- Modify: `web/app.css` near `.classification-pill` and `.page-name-summary`

- [ ] **Step 1: Write the failing helper test**

Create `test_page_classification_workflow_ui.js` with the repository's existing `extractFunction()` helper, then evaluate these functions and assertions:

```javascript
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync('web/app.js', 'utf8');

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

const sandbox = {};
vm.runInNewContext(`${extractFunction('pageNameStatus')}
${extractFunction('pageClassificationPresentation')}
${extractFunction('pendingPageCount')}
${extractFunction('visibleProjectSlides')}
this.results = {
  pending: pageClassificationPresentation({ classification: { label: '待确认' } }),
  automatic: pageClassificationPresentation({ classification: { label: '故事线-客厅' } }),
  manual: pageClassificationPresentation({ manual_classification: true, classification: { label: '故事线-餐厅' } }),
  count: pendingPageCount({ slides: [
    { number: 1, classification: { label: '待确认' } },
    { number: 2, classification: { label: '故事线-客厅' } },
    { number: 3, deleted: true, classification: { label: '待确认' } },
  ] }),
  filtered: visibleProjectSlides({ slides: [
    { number: 1, classification: { label: '待确认' } },
    { number: 2, classification: { label: '故事线-客厅' } },
  ] }, 'pending').map((slide) => slide.number),
};`, sandbox);

const plain = (value) => JSON.parse(JSON.stringify(value));
assert.deepStrictEqual(plain(sandbox.results.pending), { key: 'pending', label: '待确认', detail: '需要人工确认' });
assert.deepStrictEqual(plain(sandbox.results.automatic), { key: 'saved-system', label: '系统已保存', detail: '高置信识别' });
assert.deepStrictEqual(plain(sandbox.results.manual), { key: 'saved-manual', label: '人工已保存', detail: '' });
assert.strictEqual(sandbox.results.count, 1);
assert.deepStrictEqual(Array.from(sandbox.results.filtered), [1]);
console.log('page classification workflow UI tests passed');
```

- [ ] **Step 2: Run RED**

Run `& $node test_page_classification_workflow_ui.js`.

Expected: FAIL with `pageClassificationPresentation helper was not found`.

- [ ] **Step 3: Add the minimal pure helpers**

Add after `pageNameStatus()`:

```javascript
function pageClassificationPresentation(slide) {
  if (pageNameStatus(slide) !== "已保存") {
    return { key: "pending", label: "待确认", detail: "需要人工确认" };
  }
  if (slide?.manual_classification === true) {
    return { key: "saved-manual", label: "人工已保存", detail: "" };
  }
  return { key: "saved-system", label: "系统已保存", detail: "高置信识别" };
}

function pendingPageCount(project) {
  return (project?.slides || []).filter((slide) => !slide.deleted && pageNameStatus(slide) === "待确认").length;
}

function visibleProjectSlides(project, filter = "all") {
  const slides = Array.isArray(project?.slides) ? project.slides : [];
  if (filter !== "pending") return slides;
  return slides.filter((slide) => !slide.deleted && pageNameStatus(slide) === "待确认");
}
```

These helpers consume Task 20's final saved/pending result through `pageNameStatus()`; they do not calculate confidence or persist anything.

- [ ] **Step 4: Update `pageNameControlsHtml()` presentation**

Use `const presentation = pageClassificationPresentation(slide)` and render a status element with all three channels:

```javascript
const statusHtml = `<span class="classification-status is-${presentation.key}"><span>${escapeHtml(presentation.label)}</span>${presentation.detail ? `<small>${escapeHtml(presentation.detail)}</small>` : ""}</span>`;
```

Keep the formal classification label visible, preserve the existing editor IDs, keep saved editors hidden, and keep the exact `编辑分类` button/`aria-expanded` behavior. Do not change `saveSlidePageName()` or `patchSlidePageName()`.

- [ ] **Step 5: Add semantic state styling**

```css
.classification-status { display: inline-flex; align-items: center; gap: 8px; }
.classification-status.is-pending { color: var(--pending); background: var(--pending-surface); }
.classification-status.is-saved-system,
.classification-status.is-saved-manual { color: var(--success); background: #28342b; }
.classification-status small { color: var(--text-secondary); }
```

Never reuse `.danger` colors for pending.

- [ ] **Step 6: Run GREEN and regression**

```powershell
& $node test_page_classification_workflow_ui.js
& $node test_page_naming_ui.js
& $node test_ui_accessibility.js
```

Expected: all three pass.

- [ ] **Step 7: Commit the page presentation unit**

```powershell
git add web/app.js web/app.css test_page_classification_workflow_ui.js
git commit -m "feat: clarify saved and pending page states"
```

### Task 6: Add The Top Pending Count And Pending-Only View

**Files:**
- Modify: `web/app.js` state, `updateStats()`, `openProject()`, and task-status binding
- Modify: `web/app.css` task status and project page header rules
- Test: `test_page_classification_workflow_ui.js`

- [ ] **Step 1: Extend the failing test with filter-button markup**

Add `pageReviewFilterButtonHtml` to the extracted functions and assert:

```javascript
assert.match(sandbox.pendingButtonHtml, /待确认页面/);
assert.match(sandbox.pendingButtonHtml, />3</);
assert.match(sandbox.pendingButtonHtml, /aria-pressed="true"/);
assert.match(sandbox.allButtonHtml, /aria-pressed="false"/);
```

Populate `pendingButtonHtml` with `pageReviewFilterButtonHtml(3, 'pending')` and `allButtonHtml` with `pageReviewFilterButtonHtml(3, 'all')`.

- [ ] **Step 2: Run RED**

Run `& $node test_page_classification_workflow_ui.js`.

Expected: FAIL because `pageReviewFilterButtonHtml` does not exist.

- [ ] **Step 3: Add UI-only filter state and markup helper**

Add `pageReviewFilter: "all"` to `state`, then add:

```javascript
function pageReviewFilterButtonHtml(count, filter = "all") {
  return `<button class="pending-page-filter" type="button" data-page-review-filter="pending" aria-pressed="${filter === "pending"}"><span>待确认页面</span><strong>${Number(count) || 0}</strong></button>`;
}
```

- [ ] **Step 4: Integrate the filter in `openProject()`**

At project open:

```javascript
const pendingCount = pendingPageCount(project);
const displayedSlides = visibleProjectSlides(project, state.pageReviewFilter);
```

Render `displayedSlides` in the existing slide list. Keep the deleted-page summary outside the pending-only list and unchanged. Add a toolbar containing `pageReviewFilterButtonHtml(pendingCount, state.pageReviewFilter)` and, when filtered, a `查看全部` button.

Bind exactly one filter action:

```javascript
$("[data-page-review-filter]")?.addEventListener("click", () => {
  state.pageReviewFilter = state.pageReviewFilter === "pending" ? "all" : "pending";
  openProject(project.id);
  $("#storedPagesTitle")?.focus({ preventScroll: true });
});
```

Give the list heading `id="storedPagesTitle" tabindex="-1"`. Reset `state.pageReviewFilter = "all"` only when opening a different project or leaving project detail, not after saving one page.

- [ ] **Step 5: Synchronize the global task status button**

Set `#pendingPageCount`, enable `#pendingPageTask` only when a project is active, and mirror `aria-pressed`. The button invokes the same state transition and does not call an API.

- [ ] **Step 6: Run focused and cross-task regressions**

```powershell
& $node test_page_classification_workflow_ui.js
& $node test_page_naming_ui.js
& $node test_ui_accessibility.js
```

Expected: all pass; saved controls remain collapsed and editable.

- [ ] **Step 7: Commit the pending workflow unit**

```powershell
git add web/app.js web/app.css test_page_classification_workflow_ui.js
git commit -m "feat: focus project review on pending pages"
```

## Phase 3: Asset Hierarchy And Composition Delivery

### Task 7: Make Asset Scope And Grouping Explicit

**Files:**
- Create: `test_asset_workbench_ui.js`
- Modify: `web/index.html` asset filters and bulk toolbar
- Modify: `web/app.js` state, grouping helper, `renderAssets()`, `updateBulkToolbar()`
- Modify: `web/app.css` asset scope/filter/bulk hierarchy

- [ ] **Step 1: Write the failing grouping test**

Create `test_asset_workbench_ui.js` with this complete content:

```javascript
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync('web/app.js', 'utf8');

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

const assets = [
  { id: '1', project_id: 'p1', category: '家具' },
  { id: '2', project_id: 'p1', category: '灯具' },
  { id: '3', project_id: 'p2', category: '家具' },
];
const sandbox = {};
vm.runInNewContext(`${extractFunction('groupAssetsForDisplay')}
this.projectGroups = [...groupAssetsForDisplay(${JSON.stringify(assets)}, 'project').keys()];
this.categoryGroups = [...groupAssetsForDisplay(${JSON.stringify(assets)}, 'category').keys()];`, sandbox);
assert.deepStrictEqual(Array.from(sandbox.projectGroups), ['p1', 'p2']);
assert.deepStrictEqual(Array.from(sandbox.categoryGroups), ['家具', '灯具']);
console.log('asset workbench UI tests passed');
```

- [ ] **Step 2: Run RED**

Run `& $node test_asset_workbench_ui.js`.

Expected: FAIL because `groupAssetsForDisplay` is missing.

- [ ] **Step 3: Add the pure grouping helper**

```javascript
function groupAssetsForDisplay(assets, mode = "project") {
  const groups = new Map();
  (assets || []).forEach((asset) => {
    const key = mode === "category" ? (asset.category || "待确认") : (asset.project_id || "unknown");
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(asset);
  });
  return groups;
}
```

Add `assetGroupMode: "project"` to `state`. Replace the implicit `groupByProject` branch in `renderAssets()` with this helper while preserving existing project-name and category ordering.

- [ ] **Step 4: Add the explicit grouping segmented control**

In `assetsView`, add:

```html
<div class="asset-scope-bar" aria-label="图片显示范围">
  <div id="assetScopeSummary" class="asset-scope-summary" role="status" aria-live="polite"></div>
  <div class="segmented-control" aria-label="图片分组方式">
    <button type="button" data-asset-group-mode="project" aria-pressed="true">按项目</button>
    <button type="button" data-asset-group-mode="category" aria-pressed="false">按分类</button>
  </div>
</div>
```

Keep keyword, style, and source project visible. Put page use and image type in a native `<details class="more-filters">` disclosure, preserving their IDs and labels.

- [ ] **Step 5: Make the bulk toolbar selection-driven**

In `updateBulkToolbar()` toggle `.is-active` and `hidden` only from `selected.length`:

```javascript
const toolbar = document.querySelector(".asset-bulkbar");
toolbar?.classList.toggle("is-active", selected.length > 0);
toolbar?.toggleAttribute("hidden", selected.length === 0);
```

Do not modify `deleteSelectedAssets()` or its confirmation/data flow.

- [ ] **Step 6: Run focused regressions**

```powershell
& $node test_asset_workbench_ui.js
& $node test_performance_optimizations.js
& $node test_ui_accessibility.js
```

Expected: all pass.

- [ ] **Step 7: Commit the asset hierarchy unit**

```powershell
git add web/index.html web/app.js web/app.css test_asset_workbench_ui.js
git commit -m "feat: clarify asset scope and bulk actions"
```

### Task 8: Add A Stable Composition Delivery State Layer

**Files:**
- Modify: `test_composition_export_ui.js`
- Modify: `web/app.js` state, delivery helper, `renderComposition()`, `exportCompositionPpt()`
- Modify: `web/app.css` composition delivery status

- [ ] **Step 1: Write the failing delivery-state matrix**

Extract `compositionDeliveryState` in `test_composition_export_ui.js` and assert:

```javascript
assert.deepStrictEqual(Array.from([
  compositionDeliveryState({ hasTemplate: false }),
  compositionDeliveryState({ hasTemplate: true, busy: true }),
  compositionDeliveryState({ hasTemplate: true, error: '预览失败' }),
  compositionDeliveryState({ hasTemplate: true, ready: true }),
  compositionDeliveryState({ hasTemplate: true, confirmed: true }),
  compositionDeliveryState({ hasTemplate: true, exporting: true }),
].map((item) => item.key)), ['idle', 'busy', 'error', 'ready', 'confirmed', 'exporting']);
```

- [ ] **Step 2: Run RED**

Run `& $node test_composition_export_ui.js`.

Expected: FAIL because `compositionDeliveryState` is missing.

- [ ] **Step 3: Add the pure state helper and UI-only busy state**

```javascript
function compositionDeliveryState({ hasTemplate = false, busy = false, error = "", ready = false, confirmed = false, exporting = false } = {}) {
  if (exporting) return { key: "exporting", label: "正在导出" };
  if (error) return { key: "error", label: String(error) };
  if (busy) return { key: "busy", label: "正在更新预览" };
  if (confirmed) return { key: "confirmed", label: "预览已确认，可以导出" };
  if (ready) return { key: "ready", label: "预览已更新，等待确认" };
  if (!hasTemplate) return { key: "idle", label: "先选择整套方案模板" };
  return { key: "idle", label: "继续完成方案页面" };
}
```

Add `compositionExportBusy: false` to `state`. Set it `true` immediately before the existing export fetch and `false` in `finally`; do not alter `compositionCanExport()`, payloads, confirmation, or download behavior.

- [ ] **Step 4: Render one fixed delivery status bar**

Replace duplicated display conditionals in the current `.composition-confirm-bar` with the helper result:

```javascript
const delivery = compositionDeliveryState({
  hasTemplate: Boolean(state.compositionTemplateProjectId),
  busy: state.compositionPreviewBusy,
  error: state.compositionPreviewError,
  ready: previewCanBeConfirmed,
  confirmed: state.compositionConfirmed,
  exporting: state.compositionExportBusy,
});
```

Render `class="composition-delivery is-${delivery.key}" role="status" aria-live="polite" aria-atomic="true"`. Keep the existing confirm button disabled rules and export button gate unchanged.

- [ ] **Step 5: Style state semantics without card nesting**

The delivery layer is a full-width unframed status band. Use `--info` for busy, `--danger` only for error, `--success` for confirmed, and neutral/brand colors for idle/ready.

- [ ] **Step 6: Run focused regressions**

```powershell
& $node test_composition_export_ui.js
& $node test_ui_accessibility.js
```

Expected: both pass; the existing export gate matrix is unchanged.

- [ ] **Step 7: Commit the delivery layer unit**

```powershell
git add web/app.js web/app.css test_composition_export_ui.js
git commit -m "feat: expose composition delivery readiness"
```

## Phase 4: Responsive, Accessibility, And Full Verification

### Task 9: Lock Responsive And Accessibility Contracts

**Files:**
- Create: `test_responsive_workbench_ui.js`
- Modify: `test_ui_accessibility.js`
- Modify: `web/index.html`, `web/app.css`, or `web/app.js` only when a new assertion proves a real gap

- [ ] **Step 1: Add the responsive contract test**

Create `test_responsive_workbench_ui.js`:

```javascript
const assert = require('assert');
const fs = require('fs');
const html = fs.readFileSync('web/index.html', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');

assert.match(html, /class="mobile-task-nav"[^>]*aria-label="移动工作区导航"/);
assert.match(css, /@media \(max-width:\s*719px\)[\s\S]*\.mobile-task-nav[\s\S]*position:\s*fixed/);
assert.match(css, /padding-bottom:\s*env\(safe-area-inset-bottom\)/);
assert.match(css, /button,\s*input,\s*select,\s*summary\s*\{[^}]*min-height:\s*44px/s);
assert.match(css, /padding:[^;]*calc\(80px \+ env\(safe-area-inset-bottom\)\)/);
assert.doesNotMatch(css, /font-size:\s*clamp\([^;]*(?:vw|dvw)/);
assert.match(css, /overflow-wrap:\s*anywhere/);
console.log('responsive workbench UI contracts passed');
```

- [ ] **Step 2: Extend accessibility checks**

Add assertions to `test_ui_accessibility.js` for:

```javascript
assert.match(htmlSource, /id="taskStatusBar"[^>]*aria-label="当前任务状态"/);
assert.match(htmlSource, /id="pendingPageTask"[^>]*aria-pressed=/);
assert.match(appSource, /role="status"[^>]*aria-live="polite"/);
assert.match(cssSource, /\.classification-status\.is-pending[^}]*var\(--pending\)/);
assert.doesNotMatch(cssSource, /\.classification-status\.is-pending[^}]*var\(--danger\)/);
assert.match(cssSource, /:focus-visible/);
```

- [ ] **Step 3: Run RED or confirm already GREEN**

Run both tests. If either fails, the failure must point to a specific missing contract. Do not weaken assertions to fit an incorrect UI.

- [ ] **Step 4: Apply only the minimum corrections**

Correct the specific semantic, focus, target-size, safe-area, or wrapping selector exposed by Step 3. Do not redesign unrelated components.

- [ ] **Step 5: Run all Node tests**

```powershell
$nodeTests = @(
  'test_workbench_shell_ui.js',
  'test_page_classification_workflow_ui.js',
  'test_asset_workbench_ui.js',
  'test_responsive_workbench_ui.js',
  'test_ui_accessibility.js',
  'test_page_naming_ui.js',
  'test_composition_export_ui.js',
  'test_taxonomy_drag.js',
  'test_performance_optimizations.js'
)
foreach ($test in $nodeTests) { & $node $test; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
```

Expected: every file prints its pass message, exit code 0.

- [ ] **Step 6: Commit the responsive/accessibility unit**

```powershell
git add web/index.html web/app.css web/app.js test_ui_accessibility.js test_responsive_workbench_ui.js
git commit -m "test: lock responsive and accessible workbench behavior"
```

### Task 10: Full Regression, Browser Evidence, And Boundary Audit

**Files:**
- Modify: `.planning/80-ui-ux/progress.md`
- Modify: `.planning/80-ui-ux/findings.md` only for observed evidence
- No business files unless a failing test first proves the need

- [ ] **Step 1: Run fresh full regressions**

```powershell
foreach ($test in Get-ChildItem -Name 'test_*.js' | Sort-Object) {
  & $node $test
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& $python -m unittest discover -s . -p 'test_*.py'
git diff --check
```

Expected: all Node tests pass, the complete Python suite reports `OK`, and `git diff --check` exits 0.

- [ ] **Step 2: Verify the asset and no-dependency boundary**

```powershell
Get-Item web/assets/bronze-texture-background.webp | Select-Object Length
git diff -- package.json package-lock.json pnpm-lock.yaml pyproject.toml requirements.txt
git status --short
```

Expected: the WebP is smaller than the 1,022,903-byte source; dependency diff is empty; no `workspace_data/**`, API, migration, config, or server file is changed.

- [ ] **Step 3: Run read-only browser checks**

Use the `browser:control-in-app-browser` or `playwright` skill. Do not start/restart the formal Mur Design service if doing so could run migrations; use the already approved running service read-only, or an I-drive static mapping for shell-only checks.

Check and capture screenshots to `I:\Codex镜像\codex临时文件\mur-design-ui-assets\20260730\implementation-qa\` at:

1. 1440x900: overview, asset library, project page review, composition.
2. 1024x768: compact navigation and single-column content.
3. 390x844: main task visible in first viewport, bottom navigation visible, upload form collapsed.
4. 360x800: no horizontal overflow, long Chinese labels wrap, no content hidden behind bottom navigation.

For each viewport, use DOM evaluation to record `scrollWidth === clientWidth`, visible focus outline after keyboard navigation, 44px minimum visible mobile targets, and the active navigation's `aria-current`.

- [ ] **Step 4: Verify page review states without writing data**

Using existing read-only project data, confirm:

- pending count is visible and amber, never danger red;
- clicking pending count only changes visible grouping and `aria-pressed`;
- saved system/manual pages are collapsed and retain `编辑分类`;
- pending pages are expanded;
- no save, recognition, delete, restore, export, or upload action is triggered.

If the existing data does not contain all states, verify missing states through Node helper tests rather than editing formal data.

- [ ] **Step 5: Verify reduced motion and async states**

Emulate `prefers-reduced-motion: reduce` and confirm nonessential transitions collapse. Inspect composition idle/busy/error/ready/confirmed helpers through tests; use the live UI only for states naturally present without triggering exports or recognition.

- [ ] **Step 6: Record evidence and audit boundaries**

Append exact commands, pass counts, screenshot paths, viewport measurements, and any residual risk to `.planning/80-ui-ux/progress.md`. Run:

```powershell
$changed = @(git diff --name-only HEAD~4..HEAD)
$forbidden = @($changed | Where-Object {
  $_ -like 'workspace_data/*' -or
  $_ -like 'migrations/*' -or
  $_ -eq 'server.py' -or
  $_ -like 'config/*'
})
$forbidden
```

Expected: no forbidden path.

- [ ] **Step 7: Stop at the integration gate**

Follow the active governance at execution time. If normal gates permit Task 80 integration, use the required non-fast-forward flow and target smoke test; otherwise report commits to 00 and stop. Never infer permission to merge from this plan alone.

## Final Requirement Traceability

| Approved requirement | Plan coverage |
| --- | --- |
| Scheme B workflow-oriented workbench | Tasks 1-3 |
| Bronze texture only in brand areas, 6%-12% | Task 2 |
| Mobile import removed from default first viewport | Task 3 |
| Mobile targets at least 44px | Tasks 3 and 9 |
| High-confidence/system saved and manual saved distinction | Task 5, consuming Task 20 result only |
| Pending amber, not error red | Tasks 5 and 9 |
| Top pending count and pending-only view | Task 6 |
| Saved pages collapsed with edit access | Tasks 5-6 and existing page naming regression |
| Asset hierarchy and explicit grouping | Task 7 |
| Composition preview/export delivery status | Task 8 |
| Keyboard, dialogs, async state, reduced motion | Tasks 9-10 |
| Task 20/80 conflict avoidance | Preconditions and Task 4 |
| No business rules, API, formal data, dependencies | Every phase boundary and Task 10 audit |
