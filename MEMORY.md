# Mur Design Long-Term Memory

> This file stores durable project facts and decisions. Keep transient task status in `task_plan.md`, `findings.md`, `progress.md`, or `handoff.md`.

## Product Purpose

- Mur Design is a local interior-decoration proposal storage and image-recognition workbench.
- Core flow: import PPT/PDF -> recognize pages and images -> classify and deduplicate materials -> learn proposal templates -> compose and export new PPT pages.
- Precision is more important than automation coverage. Uncertain results must remain `待确认/其他` instead of being written as trusted classifications.

## Architecture

- `server.py` owns recognition, library access, template learning, slot matching, preview rendering, and PPT export.
- `web/app.js` and `web/app.css` own the browser UI and interaction state.
- `workspace_data` contains formal source proposals, extracted images, previews, library data, and classification results.
- `test_fixtures` and in-memory or copied libraries are the default test boundary. Do not use formal `workspace_data` for exploratory tests.
- `outputs` contains generated deliverables and previews; it is not the source of truth for the library.

## Durable Decisions

- Human-confirmed classifications have the highest priority and must never be overwritten by later recognition.
- System suggestions are prefill data until the user saves them. Automatic saving is not enabled by default.
- Legacy `classification_analysis` may support pending grouping but cannot nominate a page name by itself. A candidate requires an explicit title role or a human title alias and must resolve to an already persisted full name.
- Explicit but unregistered space headings must break inherited room context and remain pending; they must not inherit the prior room or create a new page name.
- Automatic results must keep an independent source marker such as `system-auto`; they must not impersonate human confirmation.
- Memory is layered: human-confirmed classification, system result with evidence, and operation or workflow preference. These layers must remain distinguishable and traceable.
- Models may operate only through controlled APIs and must not write the database directly.
- Unknown or cross-category recognition results fall back to `待确认/其他`, while preserving the original asset and filename.
- Page composition must preserve the source page aspect ratio. Backgrounds use cover, transparent assets use contain, and replacement assets must not inherit the original asset crop blindly.
- Direction, slot semantics, applicable page types, asset ratio, and layer order are all part of matching; a slot is not just a rectangular image placeholder.

## Data and Safety

- Local recognition uses the configured Qwen3-VL-4B-Instruct 4-bit runtime on K:; the model should be unloaded after each task to release GPU memory.
- Cloud recognition supports Alibaba Cloud Bailian and OpenAI-compatible endpoints. API keys are task-scoped inputs and must not be written to library files, logs, `MEMORY.md`, or commits.
- Before any migration or formal-data write, create an I-drive backup and compare structured data plus hashes before and after.
- Startup migrations must be tested against a copy first; they must preserve human classifications and excluded assets.
- Formal `workspace_data` migration, release, and `main` integration are controlled by task `00` only.
- Use independent branches and `.worktrees` for feature tasks. An eligible single-task subtask may merge its own verified change into `main` through the governance gate; 00 controls multi-task coordination, formal data, conflicts, rollback, and releases.
- Multiple steps within one task's ownership remain that task's single delivery; only a request crossing task ownership boundaries requires 00 coordination.
- Tasks `10` through `90` are the only persistent functional task identities. Task `00` may create narrowly scoped temporary tasks only when independent parallel work has a real efficiency benefit; each temporary task must belong to one persistent task, must not recursively spawn another temporary task, and must be archived after its integrated result is delivered. In Codex, archive is the supported removal mechanism and preserves the audit trail.
- Recovery baselines and large temporary artifacts belong under `I:\Codex镜像\codex临时文件`.

## Validation

- Python baseline: `python -m unittest`
- Python syntax: `python -m py_compile server.py`
- Node UI checks: `node test_composition_export_ui.js` and `node test_taxonomy_drag.js`
- For UI changes, verify desktop and mobile layout plus browser behavior; for export changes, render the PPT and inspect the output rather than relying only on structural assertions.
- Use the project-configured Python runtime when the system Python launcher is broken.

## Known Constraints

- Full page-level perspective metadata, ground anchors, and rug perspective transforms are not yet complete; validate living-room and bedroom templates separately.
- Complex composite assets and visually ambiguous orientations may still require human confirmation.
- `slides_test.py` may be blocked by the local GBK/artifact-tool encoding issue; use PowerPoint rendering and structural checks as the fallback evidence.
- Recognition is not guaranteed to be 100% accurate. Never trade data integrity for a higher automatic coverage rate.

## Memory Boundary

- Add only stable, non-obvious facts that will help a future task make a correct decision.
- Do not copy conversation transcripts, temporary counts, active task progress, unverified hypotheses, secrets, credentials, or raw model responses here.
- When a decision changes, update this file and record the current-task details in the appropriate planning or handoff file.
