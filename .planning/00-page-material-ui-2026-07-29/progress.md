# Progress

## 2026-07-29

- Task 20 merged into `main` as `f6e656e`.
- Task 80 and Task 30 merged into `main`; Task 30 final migration fix merged as `cf333f3`.
- Added manual-decision protection around the non-material startup migration and a regression test.
- Verification: material tests 22/22, full Python 120/120, compile pass, three Node helper suites pass, `git diff --check` pass.
- Browser CLI was not run because Node/npm are absent from PATH; bundled Node was used for helper tests only.
- Task 20 independently verified the running page: thumbnail click and Enter opened the matching viewer; no data was written.
