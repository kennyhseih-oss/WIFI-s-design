# Structured Page Classification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a first usable version of whole-deck page classification that reuses the user's existing names, groups uncertain pages for one-action saving, and never overwrites human classifications.

**Architecture:** Add a pure standard-library module for title normalization, chapter state, space context, existing-name lookup, and stable pending groups. Integrate it behind the existing page-name recognition pipeline and add an atomic group-save command. Keep `system-auto` disabled until the strict offline evaluation gate passes a production gold set; Task 80 owns shared-frontend implementation after the API contract is stable.

**Tech Stack:** Python standard library, existing `server.py` HTTP server and JSON store, `unittest`, existing Node regression tests. No new dependency.

**Source Spec:** `docs/superpowers/specs/2026-07-30-structured-page-classification-design.md`

---

## File Map

- Create `page_structure_recognition.py`: pure name catalog, bilingual normalization, chapter/space state, evidence decisions, and stable groups. It never accesses `workspace_data`.
- Create `test_page_structure_recognition.py`: isolated synthetic-deck tests.
- Modify `server.py`: adapters, persisted recognition metadata, group-save command, and HTTP route.
- Modify `test_recognition_pipeline.py`: integration, manual priority, import, idempotence, and concurrency tests.
- Modify `page_recognition_evaluation.py` and `test_page_recognition_evaluation.py`: strict structured-result adapter; no production defaults.
- Do not modify `web/app.js` or `web/app.css` in this plan. Task 80 owns their implementation after handoff.
- Do not access formal `workspace_data` in Tasks 1-7. Formal backup, gold extraction, rollout, and restart belong to 00.

## Task 1: Existing-Name Catalog

**Files:**
- Create: `page_structure_recognition.py`
- Create: `test_page_structure_recognition.py`

- [ ] **Step 1: Write failing catalog and normalization tests**

Create tests with these assertions:

```python
import unittest

from page_structure_recognition import build_page_name_catalog, normalize_page_text


class PageStructureRecognitionTests(unittest.TestCase):
    def setUp(self):
        self.prefixes = [
            {"id": "render-page", "name": "效果图页", "allow_without_suffix": False},
            {"id": "accessory-analysis", "name": "饰品分析", "allow_without_suffix": False},
        ]
        self.memories = [
            {"label": "效果图页-客厅", "prefix_id": "render-page", "suffix": "客厅"},
            {"label": "饰品分析-客厅", "prefix_id": "accessory-analysis", "suffix": "客厅"},
        ]

    def test_catalog_contains_only_persisted_full_labels(self):
        catalog = build_page_name_catalog(
            self.prefixes,
            self.memories,
            {"效果图页-客厅", "饰品分析-客厅"},
        )
        self.assertEqual(set(catalog["labels"]), {"效果图页-客厅", "饰品分析-客厅"})
        self.assertNotIn("效果图页-主卧", catalog["labels"])

    def test_text_normalization_is_stable_for_chinese_and_english(self):
        self.assertEqual(normalize_page_text(" LIVING  ROOM / Render "), "living room render")
        self.assertEqual(normalize_page_text("客厅｜效果表现"), "客厅 效果表现")
```

- [ ] **Step 2: Run RED**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py -v
```

Expected: import failure because the pure module does not exist.

- [ ] **Step 3: Implement the catalog contract**

Create these constants and public functions:

```python
ROLE_TERMS = {
    "cover": ("封面", "cover"),
    "story": ("故事线", "story", "concept", "inspiration"),
    "plan": ("平面图", "平面分析", "floor plan", "layout analysis"),
    "render": ("效果图", "效果表现", "render", "visualization"),
    "collage": ("方案拼贴", "软装方案拼贴", "moodboard", "collage"),
    "accessory": ("饰品分析", "配饰分析", "accessory", "styling analysis"),
    "brand": ("家具品牌", "品牌分析", "furniture brand", "brand analysis"),
    "back": ("封底", "thanks", "thank you"),
}

SPACE_TERMS = {
    "客厅": ("客厅", "living room", "living space"),
    "餐厅": ("餐厅", "dining room", "dining space"),
    "主卧": ("主卧", "主卧室", "master bedroom", "primary bedroom"),
    "主卫": ("主卫", "主卧卫生间", "master bathroom", "primary bathroom"),
    "厨房": ("厨房", "kitchen"),
    "卫生间": ("卫生间", "bathroom", "washroom"),
}

def normalize_page_text(value: object) -> str:
    """NFKC-normalize, lowercase, replace punctuation with spaces, collapse whitespace."""

def build_page_name_catalog(
    prefixes: list[dict],
    memories: list[dict],
    persisted_labels: set[str],
) -> dict:
    """Return labels, prefixes_by_id, labels_by_role_space, and manual title aliases."""
```

Every catalog label must already occur in `persisted_labels`. Role inference may map an existing prefix to an internal semantic role but cannot synthesize a prefix, suffix, or full label. Ignore malformed memory entries.

- [ ] **Step 4: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py -v
git add page_structure_recognition.py test_page_structure_recognition.py
git commit -m "feat: add existing page name catalog"
```

Expected: all Task 1 tests pass.

## Task 2: Chapter State And Variable Space Groups

**Files:**
- Modify: `page_structure_recognition.py`
- Modify: `test_page_structure_recognition.py`

- [ ] **Step 1: Write a failing whole-deck test**

Use a 14-page synthetic deck containing cover, story pages, plan analysis, a full living-room group, a kitchen group without collage, a master-bedroom group, and back cover. Assert:

```python
decisions = recognize_page_structure(slides, catalog)
by_number = {item["slide_number"]: item for item in decisions}
self.assertEqual(by_number[7]["space"], "客厅")
self.assertEqual(by_number[7]["role"], "accessory")
self.assertEqual(by_number[10]["space"], "厨房")
self.assertEqual(by_number[10]["role"], "accessory")
self.assertEqual(by_number[13]["space"], "主卧")
self.assertEqual(by_number[14]["chapter"], "back")
```

The deck must use both Chinese and English titles and omit the kitchen collage page.

- [ ] **Step 2: Run RED**

Run the focused unittest command. Expected: `recognize_page_structure` is missing.

- [ ] **Step 3: Implement deterministic structure decisions**

Add:

```python
ROLE_ORDER = {"render": 0, "collage": 1, "accessory": 2, "brand": 3}

def recognize_page_structure(slides: list[dict], catalog: dict) -> list[dict]:
    """Return one non-mutating evidence decision per non-deleted page."""
```

Each decision contains `slide_number`, `chapter`, `space`, `role`, `candidate_label`, `evidence`, and `confidence_tier`. Carry the current space through pages that only state their role. Missing optional roles are valid. A backward role jump without a new-space signal becomes pending. `candidate_label` is non-empty only when the exact label exists in the catalog.

- [ ] **Step 4: Add boundary tests**

Cover deleted pages, missing titles, bathroom without collage, kitchen with a bar-stool title, and conflicting role order. Evidence conflicts and insufficient evidence must produce `confidence_tier == "pending"`.

- [ ] **Step 5: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py -v
git add page_structure_recognition.py test_page_structure_recognition.py
git commit -m "feat: recognize page chapter and space sequence"
```

## Task 3: Stable Pending Groups And Representative Evidence

**Files:**
- Modify: `page_structure_recognition.py`
- Modify: `test_page_structure_recognition.py`

- [ ] **Step 1: Write failing stable-group tests**

Two unknown story pages with the same role and layout must share one group. Different role/space pairs remain separate. Repeated runs over the same inputs must return identical IDs and ordering:

```python
first = build_pending_groups(slides, decisions)
second = build_pending_groups(slides, decisions)
self.assertEqual(first, second)
self.assertEqual(first[0]["slide_numbers"], [2, 3])
self.assertEqual(first[0]["candidate_label"], "")
```

- [ ] **Step 2: Run RED**

Expected: `build_pending_groups` is missing.

- [ ] **Step 3: Implement stable grouping**

Add:

```python
def build_pending_groups(slides: list[dict], decisions: list[dict]) -> list[dict]:
    """Group uncertain pages by chapter, role, space, and coarse layout signature."""
```

Use sorted canonical JSON and SHA-256 for group IDs. Return `group_id`, `chapter`, `role`, `space`, `candidate_label`, `representative_slide_number`, `slide_numbers`, and `evidence_summary`. Do not mutate classifications or create a suffix.

- [ ] **Step 4: Preserve optional representative metadata**

Add a pure helper that accepts only manual memory and returns validated `title_aliases`, `chapter`, `space`, `role`, and `layout_signature`. Legacy records without these fields remain valid and unmodified.

- [ ] **Step 5: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py -v
git add page_structure_recognition.py test_page_structure_recognition.py
git commit -m "feat: group uncertain pages by representative"
```

## Task 4: Server Integration Without Automatic Saving

**Files:**
- Modify: `server.py:2065-2113`
- Modify: `server.py:2435-2620`
- Modify: `server.py:5619-5631`
- Modify: `test_recognition_pipeline.py:315-618`

- [ ] **Step 1: Write failing integration tests**

Add complete fixtures proving:

```python
result = recognize_existing_project_page_names(library, project)
self.assertFalse(result["automatic_saving_enabled"])
self.assertEqual(project["page_name_recognition"]["batch_id"], result["batch_id"])
self.assertTrue(project["page_name_recognition"]["groups"])
```

Also prove that `效果图页-客厅` can be suggested when persisted, `效果图页-主卧` cannot be synthesized when absent, manual/deleted pages remain unchanged, and an unchanged rerun is byte-stable.

- [ ] **Step 2: Run RED**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_recognition_pipeline.py -v
```

- [ ] **Step 3: Add a server adapter**

Add `build_structured_page_recognition(library, project) -> dict`. It builds the persisted-label catalog, calls the pure recognition/group functions, and returns version, decisions, groups, canonical `input_sha256`, stable `batch_id`, and `automatic_saving_enabled: False`.

- [ ] **Step 4: Integrate after exact memory reuse**

Update `apply_controlled_page_naming()` and `recognize_existing_project_page_names()` with these ordered rules:

1. Skip manual and deleted pages.
2. Reuse exact existing memory first.
3. Attach a structured candidate only when its complete label is persisted.
4. Attach `pending_group_id` without a label when the suffix is unknown.
5. Persist project `page_name_recognition` with batch, input hash, counts, and public groups.
6. Return memory, candidate, pending, groups, skipped, batch ID, and disabled-auto-save fields.

- [ ] **Step 5: Preserve representative evidence in manual memory**

Extend `remember_manual_classification()` only with validated structure evidence for the slide being manually saved. Never copy a system-only candidate into trusted memory.

- [ ] **Step 6: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py test_recognition_pipeline.py -v
git add server.py page_structure_recognition.py test_page_structure_recognition.py test_recognition_pipeline.py
git commit -m "feat: integrate structured page recognition"
```

## Task 5: Atomic Save For One Pending Group

**Files:**
- Modify: `server.py:2623-2664`
- Modify: `server.py:5619-5631`
- Modify: `test_recognition_pipeline.py`

- [ ] **Step 1: Write failing group-save tests**

Test a successful two-page save, a member manually changed after recognition, a stale batch, an unknown group, an invalid prefix, and a deleted member. Core assertions:

```python
result = save_page_name_group(library, project, group_id, payload)
self.assertEqual(result["saved_slide_numbers"], [7, 10])
self.assertTrue(all(slide["manual_classification"] for slide in selected_slides))
self.assertTrue(all(slide["classification"]["label"] == "饰品分析-厨房" for slide in selected_slides))
```

- [ ] **Step 2: Run RED**

Expected: missing `save_page_name_group` and `PageNameRecognitionConflict`.

- [ ] **Step 3: Implement atomic group save**

Add these exact public interfaces:

```python
class PageNameRecognitionConflict(ValueError):
    """The recognition batch or pending group changed before user save."""

def save_page_name_group(
    library: dict,
    project: dict,
    group_id: str,
    payload: dict,
) -> dict:
    """Apply one user-selected valid name to unchanged members of a pending group."""
```

Validate `expected_batch_id`, validate the existing prefix/user suffix through `validate_page_name()`, skip deleted or newly manual pages, call `save_manual_page_name()` for unchanged members, and remove saved members from the group. A new suffix is allowed only here because this is an explicit user action.

- [ ] **Step 4: Add the HTTP command**

Add POST `/api/projects/{project_id}/page-name-groups/{group_id}` under `LIBRARY_WRITE_LOCK`. Return 409 for stale batch/group, 404 for missing project, and 400 for invalid user input. Do not expose a system-only route that creates names.

- [ ] **Step 5: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py test_recognition_pipeline.py -v
git add server.py test_recognition_pipeline.py
git commit -m "feat: save pending page groups atomically"
```

## Task 6: Import-Time Grouping And Stable Reruns

**Files:**
- Modify: `server.py:2579-2620`
- Modify: `server.py:6340-6378`
- Modify: `test_recognition_pipeline.py:551-618`

- [ ] **Step 1: Write failing import tests**

Prove existing full labels are reused first, different slide counts do not force page-number inheritance, unmatched pages receive stable pending groups, no prefix/suffix/memory is created, and repeated naming over a copied project is byte-stable.

- [ ] **Step 2: Run RED**

Expected: current import naming returns no group contract.

- [ ] **Step 3: Integrate grouping into `apply_import_page_naming()`**

Keep the strict existing-label check. After exact memory reuse, create only structured candidates/groups that reference persisted full labels. Return the same public shape as the manual recognition button with automatic saving disabled. Keep the upload handler's single call and single library write.

- [ ] **Step 4: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_structure_recognition.py test_recognition_pipeline.py -v
git add server.py test_recognition_pipeline.py
git commit -m "feat: group imported pages by existing names"
```

## Task 7: Strict Evaluation Adapter

**Files:**
- Modify: `page_recognition_evaluation.py`
- Modify: `test_page_recognition_evaluation.py`

- [ ] **Step 1: Write failing adapter tests**

Prove a missing policy, unknown full name, pending decision, zero denominator, or manual-overwrite attempt makes the gate fail and leaves `automatic_saving_enabled` false. Prove a valid structured decision converts into the existing prediction schema with stable input hashes.

- [ ] **Step 2: Run RED**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_recognition_evaluation.py -v
```

- [ ] **Step 3: Implement the strict adapter**

Add `evaluate_structured_page_predictions(gold_set, project, policy) -> dict`. Convert only decisions with existing prefix, suffix/full label, evidence, source, and stable sample ID. Convert pending groups into explicit pending predictions. Delegate thresholds and canonical hashing to the current evaluation functions; add no production defaults and do not enable automatic saving.

- [ ] **Step 4: Run GREEN and commit**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest test_page_recognition_evaluation.py -v
git add page_recognition_evaluation.py test_page_recognition_evaluation.py
git commit -m "test: gate structured page auto save"
```

## Task 8: Full Verification And Task 80 Handoff

**Files:**
- Modify: `.planning/20-page-recognition/task_plan.md`
- Modify: `.planning/20-page-recognition/findings.md`
- Modify: `.planning/20-page-recognition/progress.md`
- Do not modify frontend production files.

- [ ] **Step 1: Run complete Python verification**

```powershell
$python='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $python -m unittest
& $python -m py_compile server.py page_structure_recognition.py page_recognition_evaluation.py
```

- [ ] **Step 2: Run every Node regression and frontend syntax check**

```powershell
$node='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
Get-ChildItem -File -Filter 'test_*.js' | Sort-Object Name | ForEach-Object {
  & $node $_.FullName
  if ($LASTEXITCODE -ne 0) { throw "Node regression failed: $($_.Name)" }
}
& $node --check web/app.js
```

- [ ] **Step 3: Audit safety boundaries**

Verify no `workspace_data`, output, log, backup, secret, dependency, generated, migration, infra, deploy, or config/secrets path appears in the diff. Confirm formal data hashes did not change during tests.

- [ ] **Step 4: Record the UI API contract**

Task 20 scoped findings must include the final recognition response and group-save request:

```json
{
  "memory": 0,
  "candidate": 0,
  "pending": 0,
  "skipped": 0,
  "batch_id": "stable-id",
  "automatic_saving_enabled": false,
  "groups": []
}
```

```json
{
  "expected_batch_id": "stable-id",
  "prefix_id": "accessory-analysis",
  "suffix": "客厅"
}
```

- [ ] **Step 5: Commit planning evidence**

```powershell
git add .planning/20-page-recognition
git commit -m "docs: record structured page recognition delivery"
```

- [ ] **Step 6: Apply the autonomous delivery gate**

If Task 20 is based on current `main`, all tests pass, and no shared-file conflict exists, it may perform its normal merge and backend smoke test. If Task 80/90 changed shared contracts, `main` advanced incompatibly, or a protected/formal-data path appears, stop and return the exact conflict to 00. Do not rebase or rewrite shared history.

## 00 Release Steps After Task 20 And Task 80

1. Task 80 implements the confirmed pending-group UI against the stable API contract, including the background image and desktop/mobile checks.
2. 00 merges non-conflicting Task 20/80/90 results, backs up formal data to I drive, and runs migration on a copied library.
3. 00 extracts a de-identified gold set from human-saved pages and obtains first-run statistics before defining a production policy.
4. `system-auto` remains off unless the production policy passes with human-overwrite risk equal to zero.
5. 00 restarts the service and performs import, group save, refresh, manual override, undo, and export smoke tests.

## Errors Encountered While Writing This Plan

| Error | Attempt | Resolution |
| --- | ---: | --- |
| PowerShell `rg` used mismatched escaping and reported `unclosed group` | 1 | Replaced it with a single-quoted expression and reran successfully |
| Initial combined `apply_patch` treated a plan command as a patch boundary | 1 | Split plan creation from planning-record updates; no file was changed by the failed patch |
