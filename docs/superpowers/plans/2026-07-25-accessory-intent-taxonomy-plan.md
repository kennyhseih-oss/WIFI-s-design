# Accessory Intent Taxonomy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve the recognition-stage distinction between single-item cutouts and scene reference images, while keeping category management user-controlled, safe category deletion migration, and working subcategory drag ordering.

**Architecture:** Keep the existing single-file backend and frontend structure. Add small helper functions for accessory scene normalization and drag index calculation, then route existing classification and taxonomy actions through those helpers.

**Tech Stack:** Python stdlib unittest, existing `server.py`, browser JavaScript in `web/app.js`, Node.js for a small frontend helper test.

---

### Task 1: Add Failing Backend Tests

**Files:**
- Modify: `G:/软装设计软件/test_recognition_pipeline.py`

- [ ] Add tests for default taxonomy, accessory scene normalization, cutout pillow preservation, and category deletion migration.
- [ ] Run `test_recognition_pipeline.py` and confirm failure before implementation.

### Task 2: Add Failing Frontend Drag Test

**Files:**
- Create: `G:/软装设计软件/test_taxonomy_drag.js`

- [ ] Write a Node test that extracts `taxonomyDropDestinationIndex` from `web/app.js`.
- [ ] Assert adjacent downward drag returns target index 1.
- [ ] Run the test and confirm failure before implementation.

### Task 3: Implement Backend Rules

**Files:**
- Modify: `G:/软装设计软件/server.py`

- [x] Keep the distinction between single-item cutouts and scene reference images in recognition prompts only; do not add example names to the default taxonomy.
- [x] Keep unknown or unavailable subcategories as `待确认 / 其他` instead of creating categories.
- [ ] Update full and compact classification prompts.
- [ ] Change `delete_category` to migrate assets, drafts, and memory records to `待确认 / 其他`.

### Task 4: Implement Frontend Drag Fix

**Files:**
- Modify: `G:/软装设计软件/web/app.js`

- [ ] Add `taxonomyDropDestinationIndex(sourceIndex, targetIndex)`.
- [ ] Use the helper in the drop handler instead of subtracting one when moving downward.

### Task 5: Verify

Run:

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' 'test_recognition_pipeline.py'
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' 'test_taxonomy_drag.js'
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m py_compile 'server.py'
```

Expected: all pass.
