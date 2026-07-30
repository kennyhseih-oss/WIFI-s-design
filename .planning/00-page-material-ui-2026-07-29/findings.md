# Findings

- Task 20 commit: `3c3da2c`; Task 80 commit: `565e8eaa947f59c087300e184e9eb744c3e88c1e`; Task 30 commits: `0ba6edc`, `96fb6a0` with Task 20 dependency parent.
- Task 30 keeps source files for review but excludes text/shadow assets and cover/project-info pages from reusable material candidates.
- Task 80 uses sticky desktop sidebar with responsive static fallback at widths <=930px.

- `main` initially missed Task 30 final commit `84e69af`; it was cherry-picked as `cf333f3`.
- Startup migration now applies the non-material text/shadow rule to existing assets while retaining file references.
- The rule explicitly skips `manual`, `manual-review`, `manual-delete`, and `manual-page-delete` sources so user decisions remain authoritative.
- Formal service/data were not restarted or written during this pass; migration behavior was tested against an isolated temporary library.
- The default Python and Node commands are unavailable on PATH. Codex bundled runtimes were used for verification.
- Task 20 completed a read-only browser smoke check: preview click and Enter opened the matching page/image viewer; no save API was called.
- Current `workspace_data/library.json` SHA-256 differs from the older handoff snapshot, so it was treated as existing user state and left untouched.
- After all three tasks were delivered, 00 backed up the formal library, restarted the service, and verified health/home 200 with a zero-byte error log.
- The first restart attempt failed because the user's `uu` accelerator still owned port 8765; no unknown process was killed. After the user closed it, the restart succeeded.
- Post-restart migration changed only 32 existing `page_types` fields across 787 assets; manual-source assets changed 0 and new `content-rule` changes were 0.
- Task 30 then added a conservative transparent-black text detector with a connected-component guard. Formal cleanup marked 44 assets as `content-rule/excluded`, preserved all 44 files, and changed 0 manual-source assets.
- The gallery API keeps excluded records for page/source viewing, while `web/app.js` filters them out of the reusable gallery.
