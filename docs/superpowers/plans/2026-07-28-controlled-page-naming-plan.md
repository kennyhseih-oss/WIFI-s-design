# Controlled Page Naming Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every imported project use the user-managed `XXX-YYY` page naming system, with reviewable system candidates, editable user prefixes, and no unreviewed generic page names.

**Architecture:** Add a stable prefix registry and validation helpers to the existing library model, then route import classification through a controlled naming wrapper that either reuses approved memory, creates a separate review candidate, or leaves the page pending. Extend the existing slide PATCH flow and dynamic modal pattern for candidate review and user-only prefix management; keep all writes atomic through `write_library()`.

**Tech Stack:** Python 3 standard library, existing `http.server` application, vanilla JavaScript, CSS, Python `unittest`, Node built-in `assert`/`vm`.

**Repository note:** `G:\软装设计软件` is not a Git repository. Replace commit steps with planning-file checkpoints and file-level backups; do not initialize Git as part of this work.

---

## File Map

- Modify `server.py`: prefix registry normalization, page-name parsing/validation, controlled import naming, candidate review, prefix create/rename handlers.
- Modify `test_recognition_pipeline.py`: backend registry, validation, candidate, memory protection, and rename synchronization regressions.
- Modify `web/app.js`: pure page-name helpers, candidate review controls, structured page-name editor, prefix management modal and API calls.
- Modify `web/app.css`: compact review states, structured editor, prefix modal, dark theme and mobile rules.
- Create `test_page_naming_ui.js`: zero-dependency UI helper and rendering-contract tests.
- Modify `workspace_data/library.json` only after code/tests pass: initialize prefix registry and reprocess the current 67-page project from a backup.

### Task 1: Stable XXX Prefix Registry and Validation (complete)

**Files:**
- Modify: `server.py:430-439`
- Modify: `server.py:1528-1551`
- Modify: `server.py:1647-1669`
- Test: `test_recognition_pipeline.py:1-75`

- [x] **Step 1: Write failing registry and validation tests**

Add imports and tests that exercise real helpers:

```python
from server import (
    create_page_name_prefix,
    normalize_page_name_prefixes,
    rename_page_name_prefix,
    validate_page_name,
)

def test_legacy_memory_initializes_stable_page_name_prefixes(self):
    library = {
        "classification_memory": [
            {"label": "故事线-主题"},
            {"label": "软装方案拼贴-客厅"},
            {"label": "效果图页"},
        ]
    }
    prefixes = normalize_page_name_prefixes(library)
    self.assertEqual(
        {item["name"] for item in prefixes},
        {"故事线", "软装方案拼贴", "效果图页"},
    )
    self.assertTrue(next(item for item in prefixes if item["name"] == "效果图页")["allow_without_suffix"])

def test_page_name_requires_registered_prefix_and_suffix(self):
    library = {"page_name_prefixes": [{"id": "story", "name": "故事线", "allow_without_suffix": False}]}
    parsed = validate_page_name(library, prefix_id="story", suffix="空间定位")
    self.assertEqual(parsed["label"], "故事线-空间定位")
    with self.assertRaisesRegex(ValueError, "没有找到分页类目"):
        validate_page_name(library, prefix_id="new-system-prefix", suffix="空间定位")
    with self.assertRaisesRegex(ValueError, "具体名称"):
        validate_page_name(library, prefix_id="story", suffix="")

def test_user_can_create_prefix_but_reserved_or_hyphenated_names_are_rejected(self):
    library = {"page_name_prefixes": []}
    created = create_page_name_prefix(library, "材料分析")
    self.assertEqual(created["name"], "材料分析")
    with self.assertRaises(ValueError):
        create_page_name_prefix(library, "系统-新类")
    with self.assertRaises(ValueError):
        create_page_name_prefix(library, "待确认")
```

- [x] **Step 2: Run the tests and verify RED**

Run:

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_recognition_pipeline.RecognitionPipelineTests.test_legacy_memory_initializes_stable_page_name_prefixes test_recognition_pipeline.RecognitionPipelineTests.test_page_name_requires_registered_prefix_and_suffix test_recognition_pipeline.RecognitionPipelineTests.test_user_can_create_prefix_but_reserved_or_hyphenated_names_are_rejected
```

Expected: import failure because the four helpers do not exist.

- [x] **Step 3: Implement registry normalization and validation**

Add constants and helpers with these contracts:

```python
DEFAULT_PAGE_NAME_PREFIXES = (
    ("cover", "封面", True),
    ("back-cover", "封底", True),
    ("story", "故事线", False),
    ("soft-furnishing-board", "软装方案拼贴", False),
    ("accessory-analysis", "饰品分析", False),
    ("furniture-brand-detail", "家具品牌分析与细节", False),
    ("render-page", "效果图页", True),
)
PAGE_NAME_RESERVED_VALUES = {"", "待确认", "其他", "未知", "其他/待确认"}

def normalize_page_name_prefixes(library: dict) -> list[dict]:
    """Return stable user-managed prefixes; derive once from legacy manual labels when absent."""

def validate_page_name(
    library: dict,
    *,
    prefix_id: str = "",
    suffix: str = "",
    label: str = "",
) -> dict:
    """Return {prefix_id, prefix, suffix, label}; reject unknown prefixes and invalid suffixes."""

def create_page_name_prefix(library: dict, name: str) -> dict:
    """User-authorized mutation only; append a UUID-backed non-exception prefix."""

def rename_page_name_prefix(library: dict, prefix_id: str, name: str) -> dict:
    """Atomically rewrite all slide classifications, candidates and memory labels using prefix_id."""
```

`read_library()` must expose `library["page_name_prefixes"] = normalize_page_name_prefixes(library)`. Existing data is not written merely by reading; the first user mutation or later controlled migration persists it.

`remember_manual_classification()` must store `prefix_id` and `suffix` from validated slide classification so later renames use stable identity.

- [x] **Step 4: Run targeted tests and verify GREEN**

Run the Step 2 command again. Expected: 3 tests pass.

- [x] **Step 5: Add rename synchronization test and implementation**

The test must include a confirmed slide, pending candidate and memory record sharing one prefix ID, then assert all three labels change from `故事线-*` to `叙事线-*` while suffixes remain unchanged. It must also assert a rejected duplicate rename leaves the original library unchanged.

- [x] **Step 6: Checkpoint**

Update `progress.md` with the test names and results. Do not modify formal `workspace_data/library.json` yet.

### Task 2: Controlled Import Naming and Review Candidates (complete)

**Files:**
- Modify: `server.py:1610-1817`
- Modify: `server.py:5275-5306`
- Test: `test_recognition_pipeline.py:7-75`

- [x] **Step 1: Write failing controlled-import tests**

Add these behaviors:

```python
def test_unmatched_import_never_keeps_generic_page_name(self):
    library = {"classification_memory": [], "page_name_prefixes": normalize_page_name_prefixes({})}
    project = {"id": "new", "style": "现代", "slides": [{
        "number": 1,
        "text": "两张氛围图片",
        "image_count": 2,
        "classification": {"key": "inspiration", "label": "意向图片页", "confidence": 0.48},
    }]}
    apply_controlled_page_naming(library, project)
    slide = project["slides"][0]
    self.assertEqual(slide["classification"]["label"], "待确认")
    self.assertNotIn("classification_candidate", slide)

def test_precise_unmatched_page_creates_candidate_without_formal_classification(self):
    library = {"classification_memory": [], "page_name_prefixes": normalize_page_name_prefixes({})}
    project = {"id": "new", "style": "现代", "slides": [{
        "number": 12,
        "text": "客厅\n饰品分析",
        "image_count": 6,
        "classification": {"key": "accessory", "label": "饰品分析页", "confidence": 0.86},
    }]}
    apply_controlled_page_naming(library, project)
    slide = project["slides"][0]
    self.assertEqual(slide["classification"]["label"], "待确认")
    self.assertEqual(slide["classification_candidate"]["label"], "饰品分析-客厅")
    self.assertEqual(slide["classification_candidate"]["review_state"], "pending")
    self.assertEqual(library["classification_memory"], [])
```

Also retain the existing same-length position test and add an assertion that `manual_classification=True` pages are unchanged.

- [x] **Step 2: Run tests and verify RED**

Expected: `apply_controlled_page_naming` is missing and generic labels remain.

- [x] **Step 3: Implement candidate inference and wrapper**

Add:

```python
CONTROLLED_PREFIX_BY_PAGE_KEY = {
    "render": "效果图页",
    "accessory": "饰品分析",
    "story": "故事线",
    "theme": "故事线",
    "background": "故事线",
    "furniture": "软装方案拼贴",
}

def infer_page_name_candidate(library: dict, slide: dict) -> dict | None:
    """Use only a registered prefix, confidence >= .80 and text-grounded suffix evidence."""

def apply_controlled_page_naming(library: dict, project: dict) -> dict:
    """Preserve manual pages; reuse memory; otherwise set pending plus an optional separate candidate."""
```

Implementation order inside the wrapper:

1. Preserve deleted/manual pages.
2. Save the internal generic classification as local evidence only.
3. Set formal classification to `unknown / 待确认`.
4. Call `apply_page_classification_memory()`.
5. For still-pending pages, generate a candidate only when the prefix map is unique, confidence is at least `0.80`, and a non-placeholder suffix is grounded in slide text. Fixed exceptions may omit suffix.
6. If the generated label already exists in approved memory, promote it directly as an approved controlled match; otherwise store `classification_candidate` without changing formal classification.

Candidate suffix extraction must prefer explicit room names (`客厅、餐厅、厨房、主卧、次卧室、女孩房、多功能室、卫生间、衣帽间`) and otherwise use a short Chinese title line of 2-18 characters after removing generic words such as `分析、页面、方案`. Never use `其他、未知、待确认`.

Replace the import call at `server.py:5302` with `apply_controlled_page_naming(library, project)`.

- [x] **Step 4: Run targeted and full Python tests**

Run:

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_recognition_pipeline
```

Expected: all recognition tests pass.

- [x] **Step 5: Checkpoint**

Record exact inherited/candidate/pending behavior in `findings.md`; do not reprocess current formal data yet.

### Task 3: Candidate Review and Prefix Mutation APIs (complete)

**Files:**
- Modify: `server.py:4532-4595`
- Modify: `server.py:5312-5391`
- Test: `test_recognition_pipeline.py`

- [x] **Step 1: Write failing mutation tests against pure service helpers**

Test these helpers without starting HTTP:

```python
def test_approve_candidate_writes_memory_only_after_review(self):
    library, project, slide = controlled_candidate_fixture()
    approve_page_name_candidate(library, project, slide, {})
    self.assertEqual(slide["classification"]["label"], "饰品分析-客厅")
    self.assertTrue(slide["manual_classification"])
    self.assertNotIn("classification_candidate", slide)
    self.assertEqual(library["classification_memory"][0]["label"], "饰品分析-客厅")

def test_reject_candidate_keeps_page_pending_and_does_not_write_memory(self):
    library, project, slide = controlled_candidate_fixture()
    reject_page_name_candidate(slide)
    self.assertEqual(slide["classification"]["label"], "待确认")
    self.assertNotIn("classification_candidate", slide)
    self.assertEqual(library["classification_memory"], [])
```

Add a test for approving with a changed registered `prefix_id` and edited suffix, plus rejection of an unregistered prefix.

- [x] **Step 2: Run and verify RED**

Expected: review helpers are missing.

- [x] **Step 3: Implement service helpers and routes**

Add pure helpers:

```python
def save_manual_page_name(library: dict, project: dict, slide: dict, payload: dict) -> dict:
    """Validate prefix/suffix or compatible label, save formal manual classification and memory."""

def approve_page_name_candidate(library: dict, project: dict, slide: dict, payload: dict) -> dict:
    """Approve original candidate or a user-edited registered prefix/suffix."""

def reject_page_name_candidate(slide: dict) -> dict:
    """Remove candidate and retain formal pending classification."""
```

Routes:

- `POST /api/page-name-prefixes` with `{name}`: user creates an `XXX`.
- `PATCH /api/page-name-prefixes/{prefix_id}` with `{name}`: user renames an `XXX` and synchronizes references.
- Existing `PATCH /api/projects/{project_id}/slides/{slide_number}`:
  - `{candidate_action: "approve", prefix_id?, suffix?}`
  - `{candidate_action: "reject"}`
  - `{classification: {prefix_id, suffix}}` for user edits.
  - Continue accepting legacy `{classification: {label}}`, but validate it against the registered prefix library.

Every successful mutation calls `write_library()` once. Validation failures return HTTP 400 and do not mutate the in-memory library object used for writing.

- [x] **Step 4: Run backend tests and compilation**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_recognition_pipeline
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m py_compile server.py
```

Expected: tests pass; compilation exits 0.

### Task 4: Frontend Name Helpers and Candidate Review UI (complete)

**Files:**
- Modify: `web/app.js:29-90`
- Modify: `web/app.js:451-495`
- Modify: `web/app.js:545-571`
- Create: `test_page_naming_ui.js`

- [x] **Step 1: Write failing zero-dependency UI tests**

Extract pure function declarations from `web/app.js` with `vm`, following `test_composition_export_ui.js`. Assert:

```javascript
assert.deepStrictEqual(
  Object.assign({}, splitPageName('故事线-空间定位', prefixes)),
  { prefixId: 'story', suffix: '空间定位', exception: false }
);
assert.deepStrictEqual(
  Object.assign({}, splitPageName('效果图页', prefixes)),
  { prefixId: 'render-page', suffix: '', exception: true }
);
assert.deepStrictEqual(
  Object.assign({}, buildPageNamePayload('story', '空间定位', prefixes)),
  { prefix_id: 'story', suffix: '空间定位' }
);
assert.throws(() => buildPageNamePayload('missing', '空间定位', prefixes), /分页类目/);
```

Add rendering-contract assertions that candidate HTML contains `待审核`, `通过`, `修改`, `驳回`, and never substitutes the candidate label into the formal classification pill.

- [x] **Step 2: Run and verify RED**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
```

Expected: helper extraction fails because functions do not exist.

- [x] **Step 3: Implement pure helpers and state access**

Add:

```javascript
function pageNamePrefixes() {
  return Array.isArray(state.library.page_name_prefixes) ? state.library.page_name_prefixes : [];
}

function splitPageName(label, prefixes = pageNamePrefixes()) { /* stable prefix match */ }
function buildPageNamePayload(prefixId, suffix, prefixes = pageNamePrefixes()) { /* validate */ }
function pageNameCandidateHtml(slide) { /* review-only markup; formal label stays pending */ }
function pageNameEditorHtml(slide) { /* select + suffix input + fixed exceptions */ }
```

- [x] **Step 4: Replace free-text editor with controlled review/edit controls**

In each non-deleted slide card:

- Show a restrained status badge: `已确认`, `待审核`, or `待确认`.
- If `classification_candidate` exists, show its candidate label and evidence/confidence plus `通过`, `修改`, `驳回`.
- Editing uses an `XXX` select and `YYY` text input; fixed exceptions hide/disable the suffix input.
- Candidate approval sends `candidate_action: "approve"`; rejection sends `candidate_action: "reject"`; edits send structured `classification`.
- On successful response, merge `data.slide`, rerender the current project, show a concise status, then refresh the library in the background.
- On failure, leave the current editor open and show the backend validation message.

- [x] **Step 5: Run Node tests and existing UI regressions**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_composition_export_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_taxonomy_drag.js
```

Expected: all three scripts pass.

### Task 5: User-Managed XXX Modal and Responsive Styling (complete)

**Files:**
- Modify: `web/app.js:451-495`
- Modify: `web/app.js:1290-1435` (follow taxonomy modal pattern)
- Modify: `web/app.css:251-278`
- Modify: `web/app.css:408-468`
- Test: `test_page_naming_ui.js`

- [x] **Step 1: Extend the failing UI test**

Assert the prefix manager renderer contains:

- Existing prefix names.
- A user-only `新增 XXX 类目` input/action.
- A rename action per prefix.
- No delete action.
- A warning string that rename synchronizes existing pages.

- [x] **Step 2: Run and verify RED**

Expected: prefix manager renderer is missing.

- [x] **Step 3: Implement modal behavior**

Add a compact `管理 XXX 类目` command beside the stored-pages heading. Reuse the existing `.taxonomy-modal` overlay pattern with a separate `page-prefix-modal` dialog:

- Create prefix: `POST /api/page-name-prefixes`, then replace `state.library.page_name_prefixes` from the response and rerender.
- Rename prefix: inline edit, confirm the global synchronization message, `PATCH /api/page-name-prefixes/{id}`, then reload the library.
- Do not render a delete command.
- Close on the icon button, overlay click, and Escape; restore focus to the opener.

- [x] **Step 4: Implement styles**

Use the existing quiet operational palette and 5-7 px radii. Add stable grid dimensions for prefix select, suffix input, status badge and review actions. On `max-width: 650px`, stack the structured editor and keep every button/input at full available width without overlap. Add dark-theme equivalents alongside existing slide classification dark styles.

- [x] **Step 5: Run UI tests**

Run all three Node commands from Task 4. Expected: pass.

### Task 6: Current Project Migration and End-to-End Verification (complete)

**Files:**
- Data backup: `I:\Codex镜像\codex临时文件\mur-design-backups\library-before-controlled-page-naming-<timestamp>.json`
- Modify through structured application helpers: `workspace_data/library.json`
- Update: `task_plan.md`, `findings.md`, `progress.md`

- [x] **Step 1: Run the complete automated suite before data migration**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m py_compile server.py
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_composition_export_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_taxonomy_drag.js
```

Expected: all tests pass with no warnings or tracebacks.

- [x] **Step 2: Back up formal data**

Create `I:\Codex镜像\codex临时文件\mur-design-backups` if needed and copy `workspace_data\library.json` with a timestamp. Verify source and backup lengths and SHA-256 hashes match before migration.

- [x] **Step 3: Reprocess only the current 67-page project**

Use `read_library()`, locate project `177dfe7f1f994464822c752d61f193d0`, call `apply_controlled_page_naming(library, project)`, then `write_library(library)`. Preserve any slide with `manual_classification=True`. Do not modify the old project's 49 manual memories.

- [x] **Step 4: Verify persisted data invariants**

Using structured JSON parsing, assert:

- New project still has 67 slides and 513 linked asset records.
- Old project still has 49 manual memory records.
- No non-manual new-project page uses generic labels `意向图片页、图片拼贴页、方案背景/氛围页、饰品分析页、主题页、空间效果图`.
- Every candidate references a registered prefix, has confidence >= 0.80 and remains formally `待确认`.
- Every confirmed name is a fixed exception or matches a registered `XXX-YYY`.

- [x] **Step 5: Restart and exercise the local service**

Restart the existing service on `127.0.0.1:8765`, then verify:

- `GET /api/health` returns HTTP 200.
- `GET /api/library` contains `page_name_prefixes` and the 67-page project.
- Create/rename requests reject invalid values without changing data.
- Approve/reject/edit operations persist across a library reload.
- `workspace_data/server-error.log` remains empty.

- [x] **Step 6: Browser QA at desktop and mobile widths**

Use the in-app browser/Playwright at approximately 1440x900 and 390x844:

- Open the 67-page project.
- Confirm formal labels, pending candidates and review actions do not overlap.
- Confirm `XXX` manager can create and rename a temporary test prefix, with global synchronization behavior visible.
- Remove only temporary QA state through the supported UI/API; do not alter user classifications.
- Capture screenshots under `I:\Codex镜像\codex临时文件` and summarize the visible results in `progress.md`.

- [x] **Step 7: Final checkpoint**

Mark the Codex UI work list complete, update `task_plan.md`, `findings.md`, and `progress.md`, and report any pages left `待审核/待确认` at the top of the final response.
