# Saved Page Classification Toggle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hide classification controls on saved pages behind an “编辑分类” button while keeping pending pages directly editable and replacing placeholder-only XXX/YYY UI wording with formal field names.

**Architecture:** Reuse `pageNameStatus()` as the saved-state source. Render saved editors with `hidden` and an adjacent toggle button; bind the button within the existing project render cycle. Keep backend fields, APIs, memory, and persistence unchanged.

**Tech Stack:** Vanilla JavaScript, CSS, Node `assert`/`vm` regression tests, Python `unittest`.

---

### Task 1: Lock the State and Wording Contract

**Files:**
- Modify: `test_page_naming_ui.js`

- [x] Assert saved `manualControlsHtml` contains `编辑分类`, `aria-expanded="false"`, and a hidden editor.
- [x] Assert pending `controlsHtml` has a visible editor and no `编辑分类` button.
- [x] Assert editor and manager HTML contain `页面类型（XXX）` and `细节类型（YYY）`, and do not expose standalone placeholder phrases such as `选择 XXX`, `已有 YYY`, or `新增 XXX 类目`.
- [x] Run the focused Node test and verify it fails on the old always-visible markup.

### Task 2: Implement Saved-Page Toggle and Wording

**Files:**
- Modify: `web/app.js:124-180`
- Modify: `web/app.js:529-552`
- Test: `test_page_naming_ui.js`

- [x] Change all visible page naming labels, placeholders, aria labels, manager copy, and frontend validation errors to the approved terms.
- [x] In `pageNameControlsHtml()`, render the edit button only for `status === "已保存"` and pass a hidden flag into `pageNameEditorHtml()`.
- [x] Add `togglePageNameEditor(button)` to update `hidden`, `aria-expanded`, and focus the page type select when opening.
- [x] Bind `.edit-slide-classification` buttons in `renderProjects()` and keep save behavior unchanged so successful saves re-render collapsed.
- [x] Run the focused Node test and verify it passes.

### Task 3: Responsive Styling and Complete Verification

**Files:**
- Modify: `web/app.css:278-300`
- Modify: `web/app.css` mobile page-name media rule
- Update: `task_plan.md`
- Update: `findings.md`
- Update: `progress.md`

- [x] Add `.page-name-editor[hidden] { display: none; }` and keep the compact edit button aligned in the summary row.
- [x] On mobile, let the summary wrap without stretching the edit button across the whole card.
- [x] Run Python 58-test suite, Python compile, and all three Node regressions.
- [x] Verify formal data SHA-256 is unchanged and `server-error.log` remains empty.
- [x] Browser-check a saved and pending page at 1440x900 and 390x844; verify toggle behavior, wording, focus, and no overflow.
