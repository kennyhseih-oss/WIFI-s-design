# 20 页面识别与分类记忆

## 2026-07-30 结构化页面分类 Tasks 1-8

| Task | Status | Scope |
| --- | --- | --- |
| 1. Existing-name catalog | complete | 纯模块目录与中英文归一化 |
| 2. Chapter/space state | complete | 整份 PPT 章节与可变空间组 |
| 3. Stable pending groups | complete | 稳定组 ID 与代表页证据 |
| 4. Server integration | complete | 候选/分组接入，自动保存关闭 |
| 5. Atomic group save | complete | 一次人工保存应用整组 |
| 6. Import-time grouping | complete | 导入自动分组与幂等重跑 |
| 7. Strict evaluation adapter | complete | 结构化结果接现有显式 policy 门禁 |
| 8. Verification/handoff | complete | 全量验证、API 契约和安全审计 |

## 2026-07-30 页面识别有效性返工

| Item | Status | Scope |
| --- | --- | --- |
| Baseline sync | complete | `git merge --ff-only main` 到 `4b18890`，不改写历史 |
| Catalog/title evidence RED | complete | 固定标签 fallback、动态空间目录、标题优先与分析证据 |
| Minimal recognition fix | complete | 只使用已持久化名称，未知仍待确认 |
| Full verification/handoff | complete | Python/Node/编译/安全审计/TASK_COMPLETE |

边界：不修改 `web/app.js`/`web/app.css`，不访问正式 `workspace_data`，不新增依赖，不启用 `system-auto`。

## Goal

在不接触正式 `workspace_data` 的前提下，维护页面类型（XXX）、细节类型（YYY）、既有分页命名体系复用、置信度、黄金评测集、精确识别自动保存、待确认降级、人工优先和分类记忆。

## Scope Boundaries

- 系统不得自行创建 XXX。
- 人工保存具有最高优先级，自动识别和分类记忆不得覆盖。
- 无法可靠返回结构化结果时降级为“待确认/其他”，不得丢失结果。
- 不负责图片素材分类。
- 不负责最终 PPT 导出。
- 不读取、链接、修改或迁移主工作区的正式 `workspace_data`。

## Phases

| Phase | Status | Notes |
| --- | --- | --- |
| 1. 恢复交接并确认治理边界 | complete | 已读取 AGENTS、治理文档、全局交接和记录 |
| 2. 复核页面识别、分页命名与分类记忆代码 | complete | 已沿既有函数入口读取后端、前端和测试 |
| 3. 第一阶段：黄金评测集契约与精度门禁 | complete | 不启用自动保存，不读取正式数据 |
| 4. 实现与测试 | complete | 主 RED/GREEN + 非有限 policy 补充 RED/GREEN |
| 5. 验证与交接 | in_progress | 完整验证通过，等待 00 验收 |

## 2026-07-29 Task 20 page preview and retention-role phase

| Item | Status | Notes |
| --- | --- | --- |
| Preview opens existing page/image viewer | complete | Removed the old card button; preview click and keyboard activation call `openSlideEditor`; deleted pages stay explicit restore-only |
| Downstream page-retention contract | complete | Added read-only `page_classification_role`: effect/cover/classified/project-info/pending |
| Task 30 boundary | complete | No image extraction/filtering or formal data changes; Task 30 consumes the helper |
| Focused tests | complete | Python 33/33, Node page naming UI, JS/Python syntax, diff check pass |

## 00 首轮验收返工

| Item | Status | Notes |
| --- | --- | --- |
| 可信人工保护状态 | complete | GREEN：只信任 gold `target_state`，prediction 自报被忽略 |
| gold/predictions canonical SHA-256 | complete | GREEN：完整内容 canonical 哈希，ID 保留 |
| 原始精度门禁 | complete | GREEN：Fraction 比较原始计数/分母，展示仍舍入 |
| XXX 注册表正式规则 | complete | GREEN：空/保留/连字符统一在注册表入口拒绝 |
| gold/prediction YYY 保留值 | complete | GREEN：gold 拒绝，prediction 强制 pending 并硬失败 |
| 文档、完整验证与 staged 审计 | complete | 10 文件精确暂存，cached 审计通过 |

## 00 二次验收返工

| Item | Status | Notes |
| --- | --- | --- |
| 内存 API 非 canonical 输入 | complete | RED：gold/predictions 共 6 组合均错误通过 |
| 文件/CLI 严格 JSON | complete | RED：gold/predictions 共 6 组合均未返回 invalid_json |
| canonical hard gate | complete | null 输入哈希产生稳定 hard failure，门禁失败 |
| 文档、完整验证与 staged 审计 | complete | 原 10 文件重暂存，cached 安全门禁通过 |

## 第一阶段工作项

| Item | Status | Notes |
| --- | --- | --- |
| 契约与指标设计 | complete | 00 已批准显式 policy；无业务默认值 |
| 专属设计文档与实施计划 | complete | 已写入并通过占位符、字段和空白自审 |
| TDD RED | complete | `ModuleNotFoundError: page_recognition_evaluation`，失败原因符合预期 |
| 最小评测工具 | complete | 12 项目标测试与 CLI 测试 policy 评测通过 |
| 完整验证与 00 交接 | complete | 目标 13、完整 71、编译和 3 组 Node 通过 |

## 第一阶段指标定义

- `sample_count`：有效人工黄金样本数。
- `xxx_precision`：模拟自动保存集合中 XXX 正确数 / auto-save 数。
- `yyy_precision`：模拟自动保存集合中 YYY 正确数 / auto-save 数，固定名称空 YYY 正常参与。
- `full_name_precision`：模拟自动保存集合中完整名称正确数 / auto-save 数。
- `auto_save_coverage`：auto-save 数 / 有效黄金样本数。
- `error_auto_save_rate`：完整名称错误的 auto-save 数 / auto-save 数。
- `pending_rate`：规范化待确认数 / 有效黄金样本数。
- `manual_classification_override_risk`：人工覆盖企图数 / 有效黄金样本数；企图数必须为 0。
- 任一必需分母为 0 时对应比率为 `null` 且门禁失败。

## 第一阶段运行方式

```powershell
& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py
& $env:PYTHON_BIN -m unittest
& $env:PYTHON_BIN -m py_compile server.py page_recognition_evaluation.py
& $env:PYTHON_BIN page_recognition_evaluation.py --gold test_fixtures/page_recognition_evaluation/golden-set.json --predictions test_fixtures/page_recognition_evaluation/predictions.json --policy test_fixtures/page_recognition_evaluation/test-policy.json
```

Node 回归使用 Codex 打包 Node 的绝对路径运行 `test_page_naming_ui.js`、`test_composition_export_ui.js` 和 `test_taxonomy_drag.js`。

## 2026-07-29 路由：移除用户可见内部简称

| Item | Status | Notes |
| --- | --- | --- |
| 核对截图与文案入口 | complete | 截图对应分页分类编辑器；可见简称集中在 `web/app.js` |
| TDD RED | complete | 目标 Node 测试在编辑器渲染结果的 `XXX/YYY` 禁用断言处失败 |
| 最小文案修改 | complete | 已清理占位、提示、按钮、弹窗、说明与 ARIA 文案中的内部简称 |
| Node 与语法回归 | complete | `web/` 遗漏扫描为 0；5 组 Node 和 `web/app.js` 语法检查全部通过 |
| 路由交接 | complete | 已向 Task 40 发送 `ROUTE_COMPLETE`，并向 00 留下交付摘要；未提交、未合并 |

验收边界：页面分类控件不再向用户显示内部简称；内部 `prefix_id/suffix`、完整名称拼接、人工优先和分类记忆行为保持不变。

## 2026-07-29 已导入项目页面类型识别

| Item | Status | Notes |
| --- | --- | --- |
| 受控识别设计与调用边界 | complete | 专用分页入口；不复用图片识别，不依赖 storage mode，不创建页面类型 |
| 后端 TDD RED | complete | 目标测试因 `recognize_existing_project_page_names` 尚不存在而失败，断言命中预期缺口 |
| Node TDD RED | complete | 目标测试因 `recognizeProjectPageNames` 尚不存在而失败，断言命中预期缺口 |
| 最小后端与 UI 实现 | complete | 专用入口、三态按钮和完整已有标签命中已实现；不写分类记忆 |
| 回归、提交与交付 | complete | Python 108/108、5 组 Node、Python/JS 检查及 `git diff --check` 全部通过，准备提交 |

设计决定：以已有 `classification_analysis` 为识别依据，对非人工、未删除页面重新推演。已有完整记忆命中可写为正式页面分类；未匹配结果保持“待确认”，可携带 `system-candidate` 供人工编辑，但不得写入 `classification_memory`。

## Decisions

- 固定分支：`task/20-page-recognition`。
- 固定工作区：`.worktrees/20-page-recognition`。
- scoped planning：`.planning/20-page-recognition/`。
- 根目录 `task_plan.md`、`findings.md`、`progress.md` 只读，由 00 维护。

## Errors Encountered

| Error | Attempt | Resolution |
| --- | --- | --- |
| `session-catchup.py` 无法由默认 Python 3.12 启动，报 `SyntaxError: source code string cannot contain null bytes` | 1 | 不重试同一解释器；记录为本机工具链风险，使用现有全局/scoped planning 人工恢复上下文 |
| 当前 PowerShell PATH 无 `node` | 1 | 使用 Codex 打包 Node 绝对路径完成回归 |
| scoped findings 首次追加补丁上下文少一个空格 | 1 | 补丁被完整拒绝；读取文件尾部后用精确小补丁成功 |
| 首次返工状态补丁引用了错误文件中的上下文 | 1 | 补丁被完整拒绝；读取 task_plan/progress 尾部后拆分精确更新 |
| 夹具与多个旧测试的迁移补丁有一处上下文不匹配 | 1 | 补丁被完整拒绝；先迁移 JSON，再读取短测试段精确修改 |
| 本轮首次 planning 追加补丁使用了乱码上下文 | 1 | 补丁被完整拒绝；改用 UTF-8 读取文件尾部后精确追加 |

## 2026-07-30 Precision-first candidate correction

| Item | Status | Scope |
| --- | --- | --- |
| Verify branch and clean worktree | complete | `task/20-page-recognition@f280d0c`, clean |
| RED: analysis-only role cannot nominate | complete | Failed with unintended `饰品分析-客厅` candidate |
| RED: explicit unknown space boundary | complete | Failed because `走道` inherited `厨房` |
| Preserve explicit render fallback | complete | Living/master-bedroom/bathroom fixed-render preservation test stayed green |
| Minimal recognition fix | complete | Explicit-role candidate gate plus controlled line-ordered space boundaries |
| Full verification and handoff | complete | Target 58/58, Python 167/167, Node 6/6, compile/syntax/diff/scope gates passed |

Boundaries: do not modify `web/`, dependencies, or formal `workspace_data`; keep `automatic_saving_enabled=false`.

Root cause confirmed from controlled acceptance evidence: candidate emission currently does not distinguish explicit title/manual-alias roles from `classification_analysis` role hints, and the unknown-space boundary detector does not recognize several entrance/circulation/storage/balcony headings, so a previous persisted space can leak forward.

Tooling note: the first `session-catchup.py` attempt used the broken system Python 3.12 and failed during interpreter startup with `SyntaxError: source code string cannot contain null bytes`. Do not retry that interpreter; use the project-configured runtime for tests.

Additional pre-commit review: add one loop-based sanitized test covering all seven Chinese and five English controlled boundary terms after a kitchen page; every subcase must clear inherited space and keep `candidate_label` empty.

Verification note: the first Node batch used an unset `NODE_BIN` environment variable and all six scripts plus syntax check failed before Node started. Retry once with the bundled absolute Node path reported by workspace dependencies.

Final integration choice is fixed by 00: commit on the existing Task 20 branch and keep the host-managed worktree; do not merge, push, or clean it up.
