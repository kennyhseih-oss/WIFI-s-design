# Persistent Page Classification Controls Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the page-name edit/review flow with always-visible XXX, saved-YYY, editable-YYY, and save controls that persist the user's page classification memory.

**Architecture:** Keep the existing controlled-name backend and `PATCH /api/projects/{id}/slides/{number}` contract. Build saved YYY choices in the browser from `classification_memory`, use candidates only as unsaved prefill, and always save through the existing structured `{classification: {prefix_id, suffix}}` path.

**Tech Stack:** Python standard library HTTP service, vanilla JavaScript, CSS, Node `assert`/`vm` regression tests, Python `unittest`.

---

### Task 1: Lock the New Rendering Contract with Failing Tests

**Files:**
- Modify: `test_page_naming_ui.js`

- [x] **Step 1: Replace review-flow assertions with the permanent-control contract**

Extract and test `pageNameSuffixes`, `pageNameSuffixOptionsHtml`, `pageNameEditorHtml`, and `pageNameControlsHtml`. Use two memory records under `story` and assert:

```javascript
assert.deepStrictEqual(plain(results.suffixes), ['空间定位', '客厅']);
assert.match(results.controlsHtml, /page-name-prefix-select/);
assert.match(results.controlsHtml, /page-name-suffix-select/);
assert.match(results.controlsHtml, /page-name-suffix-input/);
assert.match(results.controlsHtml, /保存分类/);
assert.doesNotMatch(results.controlsHtml, /编辑名称|通过|驳回|取消|待审核/);
```

Also assert a candidate fills the editable YYY input but does not appear as an approved status, and a manual classification wins over a stale candidate.

- [x] **Step 2: Run the test and verify RED**

Run:

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
```

Expected: FAIL because saved-YYY helpers and permanent markup are absent.

### Task 2: Implement Saved YYY Choices and Permanent Controls

**Files:**
- Modify: `web/app.js:105-160`
- Modify: `web/app.js:529-545`
- Modify: `web/app.js:590-660`
- Test: `test_page_naming_ui.js`

- [x] **Step 1: Add pure saved-YYY aggregation helpers**

Implement `pageNameSuffixes(prefixId, prefixes, memory)` to accept both structured `prefix_id/suffix` memory and legacy labels parsed by `splitPageName`, remove blanks, deduplicate, and locale-sort. Implement `pageNameSuffixOptionsHtml(...)` with an empty “选择已有 YYY” option.

- [x] **Step 2: Replace editor/review markup**

Render the controls permanently in this order:

```html
<select class="page-name-prefix-select"></select>
<select class="page-name-suffix-select"></select>
<div class="page-name-create-row">
  <input class="page-name-suffix-input">
  <button class="save-page-name">保存分类</button>
</div>
```

Remove candidate review markup, hidden editor mode, edit/cancel buttons, and the `待审核` status. Choose prefill in this priority: saved formal classification, non-pending formal classification, then system candidate.

- [x] **Step 3: Replace event bindings**

On XXX change, rebuild the YYY dropdown for the new prefix and clear the editable input. On existing YYY change, copy its value into the editable input. Keep Enter-to-save. Fixed exceptions hide/disable both YYY controls but retain the save button.

- [x] **Step 4: Always save through the manual classification path**

`saveSlidePageName()` must always submit:

```javascript
{ classification: buildPageNamePayload(prefixId, suffix) }
```

Remove `openPageNameEditor()` and `reviewSlidePageName()` plus all `candidate_action` frontend calls. Reuse `patchSlidePageName()` so errors retain the current values and successful responses re-render from persisted data.

- [x] **Step 5: Run the focused UI test and verify GREEN**

Run the Task 1 command. Expected: `page naming UI helper tests passed`.

### Task 3: Match the User's Red/Green/Blue Layout

**Files:**
- Modify: `web/app.css:278-294`
- Modify: `web/app.css:442`
- Modify: `web/app.css:488-493`

- [x] **Step 1: Define stable desktop geometry**

Use a four-part grid: XXX dropdown, existing YYY dropdown, editable YYY input, and save button inside the third `page-name-create-row`. Keep the button immediately after the green input, with 5-7 px radii and no nested card styling.

- [x] **Step 2: Define narrow-screen behavior**

At `max-width: 650px`, stack XXX and existing YYY at full width, then keep the editable input and save button in one bounded row when space permits; at very narrow widths allow that row to wrap without overlap or horizontal scrolling.

- [x] **Step 3: Remove obsolete review styles and retain dark-theme parity**

Delete `.page-name-candidate`, `.page-name-review-actions`, review-state, edit/cancel-only rules, and add dark equivalents for the new YYY select and create row.

### Task 4: Verify Persistence and Regression Safety

**Files:**
- Modify only if a regression is found: `server.py`
- Modify only if coverage is missing: `test_recognition_pipeline.py`
- Update: `task_plan.md`
- Update: `findings.md`
- Update: `progress.md`

- [x] **Step 1: Run backend persistence tests**

Run the existing tests covering `save_manual_page_name`, candidate clearing, registered prefixes, and classification memory. If coverage does not explicitly prove refresh persistence and manual priority, add a focused test before changing backend code.

- [x] **Step 2: Run the complete automated suite**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m py_compile server.py
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_composition_export_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_taxonomy_drag.js
```

Expected: all commands exit 0 with no new warnings.

- [x] **Step 3: Back up and verify formal data before browser QA**

Copy `workspace_data/library.json` to `I:\Codex镜像\codex临时文件\mur-design-backups` and verify length and SHA-256 match. No candidate-to-manual bulk migration is performed; the 9 current candidates remain unsaved prefill until the user saves them.

- [x] **Step 4: Restart and inspect the service**

Verify `/api/health`, `/api/library`, page counts, asset counts, memory counts, and an empty `workspace_data/server-error.log`. Confirm no frontend request uses `candidate_action`.

- [x] **Step 5: Browser QA**

At approximately 1440x900 and 390x844, confirm the controls are always visible, the YYY dropdown populates per XXX, selecting YYY copies into the editable field, the save button follows the editable field, fixed exceptions behave correctly, and no control overlaps. Store screenshots under `I:\Codex镜像\codex临时文件`.

- [x] **Step 6: Final checkpoint**

Update the Codex UI work list and the three persistent records with exact test results, data invariants, screenshots, and any remaining user decisions.
