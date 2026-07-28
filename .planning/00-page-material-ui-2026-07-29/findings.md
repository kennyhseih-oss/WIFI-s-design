# Findings

- Task 20 commit: `3c3da2c`; Task 80 commit: `565e8eaa947f59c087300e184e9eb744c3e88c1e`; Task 30 commits: `0ba6edc`, `96fb6a0` with Task 20 dependency parent.
- Task 30 keeps source files for review but excludes text/shadow assets and cover/project-info pages from reusable material candidates.
- Task 80 uses sticky desktop sidebar with responsive static fallback at widths <=930px.

- `main` initially missed Task 30 final commit `84e69af`; it was cherry-picked as `cf333f3`.
- Startup migration now applies the non-material text/shadow rule to existing assets while retaining file references.
- The rule explicitly skips `manual`, `manual-review`, `manual-delete`, and `manual-page-delete` sources so user decisions remain authoritative.
- Formal service/data were not restarted or written during this pass; migration behavior was tested against an isolated temporary library.
- The default Python and Node commands are unavailable on PATH. Codex bundled runtimes were used for verification.
