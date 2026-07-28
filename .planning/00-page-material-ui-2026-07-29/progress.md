# Progress

## 2026-07-29

- Task 20 merged into `main` as `f6e656e`.
- Task 80 and Task 30 merged into `main`; Task 30 final migration fix merged as `cf333f3`.
- Added manual-decision protection around the non-material startup migration and a regression test.
- Verification: material tests 22/22, full Python 120/120, compile pass, three Node helper suites pass, `git diff --check` pass.
- Browser CLI was not run because Node/npm are absent from PATH; bundled Node was used for helper tests only.
- Task 20 independently verified the running page: thumbnail click and Enter opened the matching viewer; no data was written.
- After user confirmation that `uu` accelerator was closed, 00 restarted the service after all three tasks completed. Health/home returned 200 and `server-error.log` was 0 bytes.
- Formal rollback backup: `I:\Codex镜像\codex临时文件\mur-design-service-restart-20260729-054114`; migration changed only 32 `page_types` fields, with 0 manual-source changes.
