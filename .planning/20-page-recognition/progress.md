# Progress - 20 页面识别与分类记忆

## 2026-07-30 页面识别有效性返工

- Baseline gate complete: clean worktree, `HEAD=1464aa8` was ancestor of `main=4b18890`; `git merge --ff-only main` advanced HEAD to `4b18890`.
- Next: inspect only the current catalog/normalization/role-space/group functions and target tests, then add RED fixtures before production edits.
- Pure-module inspection complete: fixed-label lookup, dynamic suffix spaces, title priority, and analysis-key role fallback are all missing; groups API shape is already correct and will be protected by tests.
- TDD RED 1: `test_page_structure_recognition.py` ran 10 tests with 3 expected failures covering fixed render fallback, dynamic suffix spaces, and title-priority/analysis-role evidence. No production code changed.
- Server integration points rechecked at `build_structured_page_recognition()` and the existing structured pipeline test. Next action is one sanitized-deck RED before implementation.
- TDD RED 2: sanitized integration fixture produced 0 candidate groups as expected before the fix.
- Target GREEN: pure structure suite 10/10 and sanitized integration fixture 1/1. Coverage includes fixed render across five spaces, dynamic multi-function/secondary-bedroom/girl/cloakroom aliases, CLOAKROOM/长辈房/青年房 title priority, unknown pending, manual protection, auto-save false, and exact group fields.
- Joint target run: 55/56 passed; existing byte-stability test failed because `MASTER BEDROOM` inherited prior `客厅` and produced a second candidate. Root cause is isolated to space-boundary detection, not hashing or group schema.
- TDD RED 3: sequential `LIVING ROOM` then unknown `STUDY ROOM` reproduced a false inherited `方案拼贴-客厅` candidate.
- Final target GREEN: structure + recognition pipeline passed 57/57, including the prior byte-stability regression and unknown-space boundary.
- Full verification: Python 165/165; `py_compile` passed for server/structure/evaluation modules; all 6 Node regressions and `web/app.js --check` passed; `git diff --check` and protected-path audit passed.
- Delivery diff is limited to `page_structure_recognition.py`, canonical input fields in `server.py`, two Task 20 test files, and Task 20 scoped planning. No formal data, web production file, dependency, or auto-save policy changed.

## 2026-07-30 结构化页面分类 Tasks 1-8

- 已加载 `using-superpowers`、`planning-with-files`、`executing-plans`、`test-driven-development`、`verification-before-completion`。
- 启动检查：`task/20-page-recognition@5e4b430`，工作区干净；`main@be02547` 和旧 Task 20 `3c3da2c` 均为 HEAD 祖先。
- 已完整读取并审查设计与实施计划；无阻塞性缺口，开始 Task 1 TDD RED。
- Task 1 RED：`ModuleNotFoundError: page_structure_recognition`，失败原因符合预期。
- Task 1 GREEN：目录与文本归一化测试 2/2 通过；未生成任何页面类型、细节类型或完整名称。
- Task 2 RED：`recognize_page_structure` 导入失败，符合预期。
- Task 2 GREEN：纯模块 4/4；章节顺序、空间继承、可选缺页、最长别名、删除/无标题/冲突降级均通过。
- Task 3 RED：`build_pending_groups` 导入失败，符合预期。
- Task 3 GREEN：纯模块 6/6；canonical SHA-256 稳定分组、代表页和手工证据校验通过。
- Task 4 已核对现有后端与集成测试入口，下一步先补结构化识别、人工优先和幂等 RED。
- Task 4 已读取完整相关函数和旧测试断言，准备写入稳定 batch/groups/auto-save-off RED。
- Task 4 定位人工记忆断言时 PowerShell/`rg` 双引号转义导致正则 `unclosed group`；未修改代码，改用单一函数名检索。

## 2026-07-29 Task 20 page preview and retention-role work

- Read the Task 20 scoped planning, governance handoff, existing page naming UI, recognition pipeline, and effect-page routing code before editing.
- TDD RED: added Node assertions for removing the stored-page "查看页面与图片" button and for opening the existing editor from the page preview; added Python assertions for a page retention-role helper.
- TDD GREEN: `web/app.js` now makes non-deleted page previews open the existing editor on click or Enter/Space and removes the old action button; `web/app.css` adds clickable/focus affordances; `server.py` adds the read-only `page_classification_role` contract for Task 30 filtering.
- No asset filtering, image extraction, formal data, or new page names were changed.
- Target checks currently green: `test_recognition_pipeline.py` 33/33, `test_page_naming_ui.js` passed, `node --check web/app.js`, `py_compile server.py`, and `git diff --check`.

## 2026-07-28

- 已启用 `using-superpowers`、`planning-with-files`、`using-git-worktrees`。
- 已创建 Codex UI 工作列表。
- 已读取根目录 `AGENTS.md` 与 `docs/multi-task-development-governance.md`。
- 已验证 `main` 干净、基线标签存在、目标分支与工作区原先均不存在、`.worktrees/` 已忽略。
- 已创建 `.worktrees/20-page-recognition` 和 `task/20-page-recognition`。
- 已读取根目录 `handoff.md` 与 `task_plan.md`，提取任务 20 的既有完成项和未实施方向。
- 已开始读取根目录 `findings.md` 与 `progress.md`；一次性输出被截断，关键结果已保存，下一步按行号分段补齐。
- 已沿全局记录给出的函数名定位任务 20 后端、前端与回归测试入口；未做全仓库重复探索。
- 已逐段阅读 XXX 注册表、名称校验、分类记忆匹配、受控候选、人工保存与降级函数体。
- 已复核导入调用点、页面 PATCH 与 XXX 管理接口；确认当前没有独立 `system-auto` 写入路径。
- 已阅读页面初判、记忆特征/写入、原子文件替换及核心页面命名测试，记录置信度校准与并发人工优先风险。
- 已阅读分页命名控件、候选预填、人工保存和记忆刷新前端代码；尚未审改 UI。
- 已阅读页面命名 UI 测试和内部页面分析规则，明确 XXX/YYY、内部分析键与图片适用页面三层边界。
- 基线验证：Python 单元测试 58/58 通过（0.615 秒）。
- 基线验证：`server.py` 编译检查通过。
- 基线验证：`test_page_naming_ui.js`、`test_composition_export_ui.js`、`test_taxonomy_drag.js` 全部通过。
- 本轮只创建 worktree 和 scoped planning，未修改业务代码，等待用户具体命令。
- 最终 Git 核对：主工作区为干净 `main`；目标工作区为 `task/20-page-recognition`，二者基线均为 `079e6a63e8b33a0a77d1e426ba585539500f450e`。
- 目标分支唯一未跟踪内容为 `.planning/20-page-recognition/` 三份任务记录；`.planning/.active_plan` 按治理规则被忽略。

## 第一阶段：黄金评测集契约与精度门禁

- 已恢复 scoped planning，无未同步会话内容。
- 已确认不读取/复制正式 `workspace_data`，不修改网页、现有公共接口或自动保存行为。
- 已进入契约设计；等待确认门禁阈值策略后写专属设计文档并开始 TDD。
- 00 已批准方案 A 及补充规则；已加载 `writing-plans` 和 `executing-plans`，执行方式为当前 worktree 内联 TDD。
- 已创建专属设计文档 `docs/superpowers/specs/2026-07-28-page-recognition-golden-evaluation-design.md`。
- 已创建实施计划 `docs/superpowers/plans/2026-07-28-page-recognition-golden-evaluation-plan.md`。

### 第一阶段错误记录

- 文档自审首次把“预期无匹配”的 `rg` 与字段扫描并行执行；`rg` 退出码 1 导致另一输出丢失。文档未变，后续改用 PowerShell 布尔扫描并分开核对。
- 设计/计划自审通过：占位项 0，policy 必填字段与硬门禁均有对应设计和测试任务，`git diff --check` 通过。
- 已进入 `executing-plans`，按用户指定在当前 worktree 内联执行，不使用子任务代理。
- 已创建 3 份脱敏 JSON 夹具和 `test_page_recognition_evaluation.py`。
- TDD RED：`& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py` 按预期失败，唯一根因是评测模块尚不存在。
- TDD GREEN：新增 `page_recognition_evaluation.py` 后目标测试 12/12 通过。
- 脱敏 CLI 夹具门禁通过；报告 policy SHA-256 为 `57eab999aa047987e89f7cded1ba94853ca95d9722b331c8832cd535f8c2445e`，且 `automatic_saving_enabled=false`。
- 实现范围审查通过；发现非有限数字 policy 的报告序列化边界，进入补充 TDD RED/GREEN。
- 补充 TDD RED 失败于缺少 `policy:not_canonical_json`；最小修复后单测 GREEN，完整目标套件 13/13 通过。
- 最终 Python：目标评测测试 13/13；完整回归 71/71（原 58 + 新 13）；`server.py` 与 `page_recognition_evaluation.py` 编译通过。
- 最终 Node：分页命名、组合导出、taxonomy 拖拽三组回归全部通过。
- 范围核对：10 个新增任务文件；受保护/正式数据/网页/依赖路径变更 0；生产 policy 夹具 0；`git diff --check` 通过。
- 第一阶段实现结束，分支和 worktree 保留，等待 00 验收；不合并 `main`。
- linked worktree 最终核对：`task/20-page-recognition`，基线/HEAD `079e6a63e8b33a0a77d1e426ba585539500f450e`；10 个交付文件未提交，尾随空白 0。

## 00 首轮验收返工

- 00 结论为暂不通过；明确要求当前 worktree 返工，不同步 main，不提交或合并。
- 已使用 `receiving-code-review` 和 `systematic-debugging` 对照现有实现，五项意见均可在当前数据流中验证。
- 下一步为五项分别新增 TDD RED；取得全部 RED 前不修改生产模块。
- 首次返工定位命令把 Windows `*.json` 当路径参数，夹具检查退出 1 并丢失并行模块输出；未改文件，后续只使用明确文件名。
- 五项独立 RED 均已取得；失败分别对应可信状态来源、双输入哈希、原始分数比较、XXX 规则和 YYY 保留值，现可进入最小修复。
- RED 1：gold `target_state.manual_classification=true`、prediction 自报 false 时旧实现 `gate_passed=true`。
- RED 2：报告不存在 `gold_sha256` / `predictions_sha256`。
- RED 3：原始 2/3 小于策略 `0.6666666666668`，旧实现因展示舍入为 `0.666666666667` 而错误通过。
- RED 4：空/保留/含连字符 XXX 未统一按正式规则拒绝，保留与连字符名称可进入注册表。
- RED 5：gold YYY=`待确认` 未产生硬失败，prediction 保留 YYY 同样缺专属 fail-closed 错误。
- GREEN 1：人工保护状态改从 gold `target_state.manual_classification` 读取；独立测试通过，prediction 自报 false 无法绕过。
- GREEN 2：报告新增 gold/predictions canonical SHA-256；同 ID 内容变化哈希变化，重排键顺序哈希不变。
- 第 3 项首次 GREEN 检查因基础夹具尚未添加可信 target_state 得到零分母；迁移夹具并删除 prediction 自报字段后重测。
- GREEN 3：门禁改用 `Fraction(原始计数, 原始分母)`，2/3 边界测试正确失败；展示指标仍保留 12 位舍入。
- GREEN 4：gold XXX 注册表拒绝空白、正式保留名和含连字符名称，独立测试通过。
- GREEN 5：gold/prediction 普通 YYY 保留值分别拒绝或强制 pending；独立测试通过。
- 返工目标套件当前 18/18 通过；设计、实施计划、夹具和 scoped planning 已同步五项新契约。
- 返工最终验证：目标测试 18/18；完整 Python 76/76（原 58 + 新 18）；`server.py` 与评测模块编译通过；三组 Node 回归通过。
- CLI 仍为 `automatic_saving_enabled=false`；gold SHA-256=`d1b7a3f266442c171fb122ed0ad1ad64af60a698eca959f7706a61b8e8ea1a78`；predictions SHA-256=`4a4a5ed3191d766ca03ff130fc7e5eca320a9c2ad224b54ee353304dd4b28f35`；test policy SHA-256=`57eab999aa047987e89f7cded1ba94853ca95d9722b331c8832cd535f8c2445e`。
- 第一次 cached 审计：staged 10、missing 0、extra 0、forbidden 0、>1MB 0、unstaged 0、untracked 0；`git diff --cached --check` 通过。
- 未提交、未合并；等待 00 二次验收。

## 00 二次验收返工

- 00 保留“不提交、不合并”要求；原 10 文件继续 staged。
- 已使用 `receiving-code-review` 与 `systematic-debugging` 核对新增 P1，确认根因位于哈希失败未进入 hard gate，以及默认 JSON parser 接受非有限常量。
- 下一步先新增内存 API 与文件/CLI 两组 RED；取得 RED 前不修改生产模块。
- 内存 API RED：gold/predictions 分别注入 NaN、Infinity、-Infinity，6/6 子场景均错误 `gate_passed=true`。
- 文件/CLI RED：对应 6/6 子场景均被默认 `json.loads` 接受，未返回 `input:<label>:invalid_json` 且错误通过。
- 内存 API GREEN：gold/predictions 的 NaN、Infinity、-Infinity 共 6 个子场景均产生稳定 hard failure，严格 JSON 报告可输出。
- 文件/CLI GREEN：对应 6 个子场景均返回 `invalid_json`，CLI 退出码 1。
- 返工目标套件当前 20/20 通过；设计、计划和 scoped planning 已同步新增 canonical 输入硬门禁。
- 三次验收前验证：目标测试 20/20；完整 Python 78/78（原 58 + 新 20）；`server.py` 与评测模块编译通过；三组 Node 回归通过。
- 合法 CLI 哈希保持：gold=`d1b7a3f266442c171fb122ed0ad1ad64af60a698eca959f7706a61b8e8ea1a78`；predictions=`4a4a5ed3191d766ca03ff130fc7e5eca320a9c2ad224b54ee353304dd4b28f35`；test policy=`57eab999aa047987e89f7cded1ba94853ca95d9722b331c8832cd535f8c2445e`；自动保存关闭。
- cached 审计：staged 10、missing 0、extra 0、forbidden 0、>1MB 0、binary 0、unstaged 0、untracked 0；`git diff --cached --check` 通过。
- 未提交、未合并；等待 00 三次验收。
- 尚未修改业务代码，尚未访问正式 `workspace_data`。

## Tooling Issue

- 默认 Python 3.12 无法运行 planning 恢复脚本；已记录错误，未重复失败操作。
- scoped findings 首次追加补丁因上下文少一个空格而被拒绝；文件未改变，改用精确尾部上下文后成功。
- 直接调用 `node --version` 失败，因为当前 PATH 无 Node；不重试同一命令，改用 Codex 打包依赖定位器。

## 2026-07-29 路由：移除用户可见内部简称

- 已回执 `ROUTE_ACK route-40-20-20260729-001`。
- 发现当前 Codex worktree 曾绑定旧分支/旧基线，按治理协议暂停并上报 00，未修改业务文件。
- 00 已完成 worktree 收敛；当前为 `task/20-page-recognition@e718433`，状态干净。
- 已核对用户截图和 `web/app.js` 首轮命中；确认范围为分页分类的用户可见文案，不改变内部命名体系。
- 已创建本轮 UI 工作列表；下一步进入 Node 文案测试 RED。
- 已修改 `test_page_naming_ui.js` 的文案契约：要求编辑器、管理弹窗和 `web/app.js` 均不再包含 `XXX/YYY`，生产文件尚未修改。
- TDD RED 已确认：目标 Node 测试退出码 1，首个失败位于编辑器 HTML 的 `/XXX|YYY/` 禁用断言；实际输出仍含旧占位文字和 ARIA 标签。
- 最小实现已完成：仅替换 `web/app.js` 的用户可见简称，并将管理行的 `XXX-YYY` 展示改为“组合名称”；内部命名逻辑未改。
- TDD GREEN：`test_page_naming_ui.js` 退出码 0，输出 `page naming UI helper tests passed`。
- 遗漏扫描：整个 `web/` 中 `XXX|YYY` 命中为 0。
- 已确认 Node 回归集合为分页命名、taxonomy 拖拽、可访问性、性能优化和组合导出共 5 组；下一步全量执行。
- Node 全量回归通过：`test_page_naming_ui.js`、`test_taxonomy_drag.js`、`test_ui_accessibility.js`、`test_performance_optimizations.js`、`test_composition_export_ui.js` 均退出码 0。
- `node --check web/app.js` 通过，无 JavaScript 语法错误。
- 最终独立复核：5/5 Node 通过，`web/` 简称命中 0，预期变更文件 5，staged 文件 0，分支为 `task/20-page-recognition@e718433`。
- 已向 Task 40 发送 `ROUTE_COMPLETE route-40-20-20260729-001`，并向 00 发送完成摘要；未提交、未合并。

## 2026-07-29 A332-CCD 导入前识别准备

- 收到 00 跨任务协调：仅准备 Task 20 识别路径，目标 `project_id=177dfe7f1f994464822c752d61f193d0`，不读取或写入正式数据，等待 Task 10 和 00 正式执行指令。
- 已读取 `MEMORY.md` 的长期数据保护约束及分页识别代码入口；初核确认新页面类型仅由人工 API 创建，受控识别的未命中结果保持待确认。
- 已完成只读函数与回归核对：Task 10 的导入前置应调用 `apply_import_page_naming()`，不是会产生候选的常规受控识别路径；待继续核对其调用点。
- 已确认导入处理会在正式写库前调用 `apply_import_page_naming()`；Task 20 无需新增代码或接口。
- 只读回归验证：`test_recognition_pipeline.py` 31/31 通过。
- 准备工作结束，等待 Task 10 的导入前置状态和 00 的正式执行指令；未读取或写入正式 `workspace_data`。

## 2026-07-29 A332 已导入项目只读评估

- 收到 00 追加问题：评估已导入项目的安全只读分类与候选生成能力；不读取或写入正式数据，不新增接口。
- 已确认受控分页函数均原地修改传入项目；深拷贝可隔离推演，但当前不存在受支持的项目级 dry-run 入口。
- 已核对现有识别 API：仅处理图片素材，且 A332 `storage=pending` 会被拒绝；没有分页命名候选入口。
- 已确认不能对正式 A332 直接调用受控分页函数：它会重置非人工页，可能覆盖 10 页 `import-memory` 结果。结论与最小只读预览方案已准备回报 00；未读写正式数据，未新增代码或接口。

## 2026-07-29 已导入项目页面类型识别

- 00 转交用户已确认的新功能：当前方案点击“识别页面类型”后运行专用分页名称识别；不调用图片识别、不要求 storage mode。
- 设计已限定为 Task 20：复用已有页面类型/细节类型/记忆，不创建页面类型；人工与删除页不覆盖；不确定结果保留待确认候选，不写分类记忆。
- 当前进入 TDD RED，尚未修改生产后端或网页代码。
- 定位 API 测试时，PowerShell 下 `rg test_*.py` 触发 Windows 路径通配符错误（退出码 1）；未修改文件，改为使用 `rg --glob 'test_*.py'`。
- TDD RED：后端目标测试失败于 `AssertionError: recognize_existing_project_page_names is not implemented`；Node 目标测试失败于 `Error: recognizeProjectPageNames helper was not found`。两项均为预期的缺失功能失败。
- 首次 GREEN 补丁被 `apply_patch` 完整拒绝：`openProject` 局部变量上下文不匹配；未修改生产文件，已读取精确上下文并拆分补丁。
- 首次 GREEN 运行时 Node 断言过窄（要求按钮文本紧邻 `>`，但按钮存在 aria 属性）；已改为校验按钮 id、属性和状态文本，不放宽功能契约。
- 最小实现已完成：`server.py` 新增 `recognize_existing_project_page_names()` 与 `POST /api/projects/{id}/page-name-recognition`；`web/app.js` 新增“识别页面类型”按钮、running/completed/failed 三态和完成后刷新。
- 后端目标测试 GREEN：1/1；Node 页面命名目标测试 GREEN，输出 `page naming UI helper tests passed`。
- 完整 Python 回归：108/108 通过；`server.py`、`page_recognition_evaluation.py` 编译通过。
- 完整 Node 回归：页面命名、taxonomy 拖拽、可访问性、性能优化、组合导出 5/5 通过；`web/app.js` 语法检查通过。
- 提交前最终验证：Python 108/108、5 组 Node、Python/JS 检查和 `git diff --check` 全部通过；没有调用正式方案或 `workspace_data`。
- 预期交付文件 7 个：`server.py`、`web/app.js`、2 个目标测试和 3 个 Task 20 scoped planning 文件。
## 2026-07-30 Session recovery after platform interruption

- Resumed at Task 4 only; Tasks 1-3 remain complete at commits `1f30898`, `3bf362b`, and `91a2f98`.
- Session catch-up and `git diff --stat` agree that Task 4 production/test/planning changes are uncommitted.
- Task 4 RED evidence was already recorded before interruption. The next action is the focused GREEN rerun after updating two obsolete assertions to the approved structured-recognition contract.
- Recovery read attempt 1 failed because the implementation plan does not use the expected `### Task 4:` heading. No files changed; next attempt uses a literal `Task 4` heading search before slicing.
- Remaining plan rechecked at exact Tasks 4-8 sections: Task 5 batch/group conflict safety, Task 6 import grouping and byte-stable reruns, Task 7 strict offline evaluation with auto-save disabled, and Task 8 full Python/Node/syntax/safety verification plus API handoff.
- Task 4 GREEN: `python -m unittest test_page_structure_recognition.py test_recognition_pipeline.py -v` passed 40/40. Structured recognition now returns stable batch/hash/groups with `automatic_saving_enabled=false`, suggests only persisted full names, and preserves manual/deleted pages.
- Planning status patch attempt 1 was rejected because PowerShell had displayed the UTF-8 Chinese row as mojibake. No partial edit occurred; retry will read the table explicitly as UTF-8 and patch its exact text.
- Task 4 committed as `8c566ff` (`feat: integrate structured page recognition`) after focused 40/40 GREEN and staged diff checks.
- Task 5 discovery attempt 1 used a shell-style `test_*.py` positional glob that `rg` rejects on Windows. No code changed; retry uses `rg -g 'test_*.py'` and the already located server ranges.
- Task 5 integration points confirmed: `save_manual_page_name()` at `server.py:2768` and the locked project recognition route at `server.py:5764`. Next step is RED tests for atomic group save and HTTP status mapping.
- Task 5 test-pattern search returned exit 1 because no existing Python test directly exercises the HTTP handler; the parallel read was cancelled. No files changed. Retry tolerates zero matches and reads the target fixture separately.
- Task 5 fixture review complete: tests can build recognition groups through `recognize_existing_project_page_names()`, then call the wished-for group API. No production edit begins until those tests fail for the missing interfaces/route.
- Task 5 RED observed: `python -m unittest test_recognition_pipeline.py -v` failed at import because `PageNameRecognitionConflict` is not yet defined. This confirms the test targets the missing public API.
- Task 5 RED/GREEN route cycle complete: missing POST path first fell through to default 404; after adding the locked group route, the focused suite passed 47/47, including atomic success and 404/409/400 status mapping. `automatic_saving_enabled` remains false.
- Task 6 discovery: import naming remains a separate legacy function at `server.py:2816`; it must be adapted to the same structured recognition response without changing the importer’s one-call/one-write behavior.
- Task 6 GREEN: import naming now preserves the original analysis, delegates to structured recognition, returns stable groups/batch/hash with auto-save disabled, and maps sources to `import-memory`/`import-controlled`. Focused import tests passed 4/4; Tasks 4-6 joint suite passed 50/50.
- Task 7 discovery: existing evaluation tests already cover explicit policy, canonical hashes, raw precision gates, trusted manual target state, and NaN/Infinity fail-closed behavior. Adapter work will be additive and schema-only.
- Task 7 API confirmed: `evaluate_page_recognition(gold_set, predictions, policy)` is the sole gate; `evaluate_page_recognition_files()` handles strict JSON parsing. The new adapter must build the existing predictions document and delegate, preserving report hashes and disabled auto-save.
- Task 7 RED observed: `python -m unittest test_page_recognition_evaluation.py -v` failed at import because `evaluate_structured_page_predictions` is missing. Tests now define the structured decision/group contract and hard-failure expectations.
- Task 7 implementation check exposed one minimal dependency omission: adapter conversion reached `copy.deepcopy()` without importing `copy`; root cause is isolated to the new module import list.
- Task 7 GREEN: `python -m unittest test_page_recognition_evaluation.py -v` passed 24/24. Structured decisions/groups convert to the existing schema, stable batch/input hashes are retained, unknown/incomplete/persisted-name evidence failures fail closed, and auto-save remains disabled.
- Task 8 started: final recognition/group-save API contract is recorded in scoped findings. Remaining work is complete Python/compile/Node verification, safety audit, and final planning commit.
- Task 8 verification complete: full Python `unittest` passed 158/158; `py_compile` passed for `server.py`, `page_structure_recognition.py`, and `page_recognition_evaluation.py`; all 5 Node regressions and `web/app.js --check` passed;脱敏 CLI gate passed with 64-character gold/predictions/policy hashes and auto-save disabled.
- Safety audit complete: `git diff --check` passed; relative to `be02547`, only backend/evaluation modules, target tests, and Task 20 scoped planning changed. No frontend production file, formal data, dependency, generated/migration, infra/deploy, or secret path was touched.
- Regression investigation: same-project history exclusion exists only in the position branch of `apply_page_classification_memory()`; content ranking still sees all projects. Next action is the mandated TDD RED fixture and minimal filter.
- Regression RED observed: `test_content_memory_excludes_target_project_but_keeps_cross_project_memory` fails because content matching selects target history label `封底`; expected cross-project `故事线-主题`.
- Regression GREEN: minimal `project_id` filter added to content ranking; target regression plus `test_recognition_pipeline.py` passed 46/46. No automatic-saving, frontend, or formal-data behavior changed.

## 2026-07-30 Precision-first candidate correction

- Resumed on clean `task/20-page-recognition@f280d0c`; latest controlled acceptance evidence is sufficient, so no broad exploration or formal-data access is needed.
- `session-catchup.py` attempt 1 hit the known broken system Python 3.12 startup (`source code string cannot contain null bytes`); the same interpreter will not be retried.
- Scoped plan records the two confirmed roots: analysis-only roles can nominate labels, and unknown explicit space headings can inherit the previous persisted space.
- Next action is TDD RED in sanitized Task 20 tests only; production code remains unchanged until expected failures are observed.
- Added sanitized tests for `LIVING ROOM + legacy accessory=.86` and `SOFT DECORATION / 走道` after a kitchen page; the existing fixed-render test already covers living room, master bedroom, and bathroom headings.
- Located the configured bundled runtimes via `PYTHON_BIN`/workspace dependencies; all tests will use that Python executable, avoiding the broken system Python.
- TDD RED confirmed: 3 focused tests ran, 2 failed for the intended behaviors. Analysis-only accessory produced `饰品分析-客厅`, and `走道` inherited `厨房`; the explicit fixed-render test passed.
- Minimal GREEN: candidate lookup now requires an explicit title/manual-alias role; analysis-only roles remain in pending evidence. Controlled boundary terms are resolved line-by-line before inherited space is used.
- Focused GREEN: all 3 tests passed, including preservation of the fixed `效果图页` fallback for explicit render headings.
- First 57-test target run exposed one obsolete fixture assertion: it still expected an analysis-only collage role to nominate `方案拼贴-衣帽间`. Production behavior correctly kept that page pending under the new contract; the fixture now asserts pending role/space evidence with an empty candidate instead.
- Target GREEN rerun: `test_page_structure_recognition.py` plus `test_recognition_pipeline.py` passed 57/57. Existing group-field, manual-page protection, persisted-only naming, and disabled-auto-save assertions remain green.
- Diff review confirms the implementation is limited to `page_structure_recognition.py`, two Task 20 test modules, and three scoped planning files; no server or web production file changed.
- Full Node regression set currently contains 6 scripts: page naming, taxonomy drag, composition export, performance, accessibility, and workbench shell.
- First full verification batch: Python 166/166 passed; Python compile and `git diff --check` passed. Node did not start because `NODE_BIN` was unset, so this is a runner invocation error rather than a test failure.
- 00 pre-commit review requires direct loop coverage for every controlled Chinese/English space boundary; adding that sanitized test before rerunning target and full gates.
- Added one loop-based sanitized test with 12 subcases: seven Chinese terms and five English terms. All subcases use an explicit accessory role after kitchen, prove the recognized space is not kitchen, and require an empty pending candidate.
- Focused boundary/role/render verification passed 4/4.
- Target suite rerun passed 58/58 after adding all boundary subcases.
- Fresh full verification passed: Python 167/167; Python compilation; all 6 Node regressions; JavaScript syntax; and `git diff --check`.
- Scope audit lists exactly 6 files: `page_structure_recognition.py`, two Task 20 Python tests, and three Task 20 scoped planning files. No `server.py`, `web/`, dependency, generated/protected path, or formal data changed.
- Local contract review found no group-field/API changes. `automatic_saving_enabled=false`, persisted-only candidates, and manual/deleted-page protection remain covered by the 58-test target suite.
- The code-review subagent step is unavailable because current collaboration governance forbids spawning agents without explicit authorization; completed the same requirement/scope/diff review locally.
- Host-managed worktree detected (`git-dir != git-common-dir`); per 00 instruction, commit on the current Task 20 branch and keep the worktree without merge/push/cleanup.
