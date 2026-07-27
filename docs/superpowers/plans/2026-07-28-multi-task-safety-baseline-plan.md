# Mur Design Multi-Task Safety Baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a reproducible Git, backup, worktree, integration, rollback, and formal-data release baseline without changing Mur Design business behavior or formal data.

**Architecture:** Keep source code, tests, project documentation, and durable planning records in Git. Keep formal `workspace_data`, exports, reference decks, logs, caches, backups, and worktrees outside Git; preserve them through timestamped I-drive backups and SHA-256 manifests. Use `main` only for 00 integration, with one fixed isolated branch/worktree per long-term task.

**Tech Stack:** Git, PowerShell, bundled Python 3, bundled Node.js, existing Python unittest and Node regression scripts.

---

### Task 1: Inventory and immutable source fingerprints

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

- [x] **Step 1: Record the current Git and filesystem state**

Run the bundled Git executable to confirm no repository exists, list top-level directories, and record directory sizes. Do not modify source or data.

- [x] **Step 2: Record pre-change business fingerprints**

Calculate SHA-256 for `server.py`, `vision_worker.py`, `web/app.js`, `web/app.css`, `web/index.html`, and `workspace_data/library.json`. Record file counts and total bytes for `workspace_data`, `outputs`, and `设计方案资料`.

- [x] **Step 3: Update persistent planning records**

Write the inventory, fingerprints, errors, and decisions into the root planning files.

### Task 2: Create the I-drive recovery baseline

**Files:**
- Create externally: `I:\Codex镜像\codex临时文件\mur-design-baselines\<timestamp>\code`
- Create externally: `I:\Codex镜像\codex临时文件\mur-design-baselines\<timestamp>\workspace_data`
- Create externally: `I:\Codex镜像\codex临时文件\mur-design-baselines\<timestamp>\outputs`
- Create externally: `I:\Codex镜像\codex临时文件\mur-design-baselines\<timestamp>\设计方案资料`
- Create externally: `I:\Codex镜像\codex临时文件\mur-design-baselines\<timestamp>\manifests`

- [x] **Step 1: Create a timestamped baseline directory on I drive**

Store the resolved path in the session and in `progress.md`. Never place multi-gigabyte backup output on C drive.

- [x] **Step 2: Copy source and collaboration records**

Copy all trackable code, tests, `web`, `docs`, `.planning`, `.superpowers`, and root Markdown/PowerShell files. Exclude `.planning/.active_plan`, `workspace_data`, `outputs`, `设计方案资料`, `__pycache__`, `.git`, and `.worktrees`.

- [x] **Step 3: Copy formal and local project data**

Use `robocopy` with bounded retries to copy complete `workspace_data`, `outputs`, and `设计方案资料` directories to the timestamped baseline.

- [x] **Step 4: Generate and compare SHA-256 manifests**

Generate sorted manifests containing relative path, byte length, and SHA-256 for each source and destination group. Require matching counts, lengths, relative paths, and hashes before continuing.

### Task 3: Define Git and collaboration boundaries

**Files:**
- Create: `.gitignore`
- Create: `docs/multi-task-development-governance.md`
- Modify: `docs/codex-task-setup-guide.md`

- [x] **Step 1: Create the ignore policy**

Ignore `/workspace_data/`, `/outputs/`, `/设计方案资料/`, `/.worktrees/`, `/.planning/.active_plan`, Python caches, virtual environments, Node dependencies, logs, PIDs, temporary files, archives, PowerPoint/PDF exports, and editor/OS local files.

- [x] **Step 2: Write the fixed branch and worktree map**

Use branches `task/10-import-data`, `task/20-page-recognition`, `task/30-asset-library`, `task/40-template-layout`, `task/50-composition`, `task/60-export-delivery`, `task/70-llm-memory`, `task/80-ui-ux`, and `task/90-performance`, with matching directories under `.worktrees/`.

- [x] **Step 3: Write integration and release gates**

Document that only 00 may merge into `main`, migrate or restore formal data, tag releases, and publish. Require task handoff records, focused tests, full 00 regression, source/data backup, rollback point, and post-release health checks.

- [x] **Step 4: Document worktree-local planning state**

Each worktree keeps its own ignored `.planning/.active_plan` and task-scoped plan directory. No task may use or overwrite another task's planning files or formal data.

### Task 4: Initialize and stage the Git baseline

**Files:**
- Create: `.git/`

- [x] **Step 1: Initialize `main`**

Run bundled Git with `git init -b main`, confirm this is a normal primary checkout, and verify it is not a linked worktree or submodule.

- [x] **Step 2: Validate ignore behavior before staging**

Require `git check-ignore -v` to match `workspace_data/library.json`, `outputs`, `设计方案资料`, `.worktrees`, `.planning/.active_plan`, `__pycache__`, and log files.

- [x] **Step 3: Review the complete staged file list**

Stage all allowed files. Reject the commit if any formal data, reference deck, output, cache, log, backup, temporary file, secret-like filename, or file larger than 10 MB appears.

- [x] **Step 4: Preserve the reviewed staged candidate**

Do not commit yet. Keep the reviewed files staged while business tests, data fingerprints, and service health are verified; the final evidence must be included in the baseline commit.

### Task 5: Verify business, data, and worktree readiness

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

- [x] **Step 1: Run all existing tests with bundled runtimes**

Run bundled Python unittest discovery, compile `server.py` and `vision_worker.py`, and run `test_page_naming_ui.js`, `test_composition_export_ui.js`, and `test_taxonomy_drag.js` with bundled Node.js. Require zero failures.

- [x] **Step 2: Verify business code and formal-data recovery points**

Recalculate all business-code fingerprints and require them to match the pre-change values. Preserve the original `library.json` in the stopped-state full backup, preserve the existing startup-normalized result separately, verify that manual/manual-review data and classification memory did not change, and require the current normalized hash to remain stable through all tests. Check all source and backup manifests again.

- [x] **Step 3: Update durable records with fresh evidence**

Record the backup path, manifest results, test counts, data hash, service health, worktree creation commands, rollback steps, and the exact condition under which tasks 10 through 90 may start. Stage these final documentation changes and re-run the staged-file safety review.

- [x] **Step 4: Create the baseline commits and tag**

Create root commit `chore: establish Mur Design safety baseline`, then commit the final verification records and create annotated tag `baseline-2026-07-28` on that clean final state. If no Git identity exists, set repository-local identity to `Mur Design 00 <mur-design-00@local>` and record it before committing.

- [x] **Step 5: Verify Git boundaries and cleanliness**

Require a clean `git status`, exactly one baseline branch, the baseline tag, zero ignored-path violations in `git ls-files`, and a successful `git check-ignore` for `.worktrees`.

- [x] **Step 6: Verify the running service after commit**

Check the existing service health endpoint without starting recognition or generation work. Confirm the error log has no new baseline-related error.

- [x] **Step 7: Hand off the baseline**

Report the immutable commit ID, tag, backup path, manifest results, test counts, unchanged data hash, and the exact condition under which tasks 10 through 90 may start.
