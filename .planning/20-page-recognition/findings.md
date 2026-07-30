# Findings - 20 页面识别与分类记忆

## 2026-07-30 页面识别有效性返工基线

- 00 提供正式只读证据：当前识别结果为 49 pending、38 groups、0 candidate groups；Task 20 不读取该正式数据或其备份。
- 已安全快进：`task/20-page-recognition` 从 `1464aa8` 通过 `git merge --ff-only main` 到 `4b18890`；无 rebase/reset/强推，worktree 干净。
- 已批准的最小设计：固定 `allow_without_suffix` 标签允许跨空间 fallback；空间目录来自已持久化 suffix 与受控别名；role/space 先看标题区，分析 key 仅作缺少标题时的受控 role 证据；候选仍必须唯一映射到已持久化完整名称。
- Current catalog stores fixed `allow_without_suffix` names only at `(role, "")`; a render decision with `客厅/主卧/卫生间` therefore cannot retrieve the persisted fixed `效果图页`.
- Current `SPACE_TERMS` is a static six-space table and label suffixes are reduced through it. Persisted suffixes such as `多功能室/次卧室/女孩房/衣帽间` become empty space keys and can collide into ambiguity.
- Current recognizer uses `title or text`; when `title` is absent it semantically scans the entire body, so a later `living room` phrase can outrank a page-head `CLOAKROOM`. `classification_analysis.key/confidence` is not used.
- `build_pending_groups()` already exposes the required stable fields: `group_id/chapter/role/space/candidate_label/representative_slide_number/slide_numbers/evidence_summary`; this public shape must remain unchanged.
- Pure-module RED produced exactly three expected failures: fixed render candidates were all empty; dynamic persisted spaces failed for `多功能室/女孩房/衣帽间`; and page-head `CLOAKROOM` plus high-confidence analysis role produced no candidate. Unknown-space/low-confidence cases and the group-field guard already pass.
- Server adapter passes catalog decisions directly into `build_pending_groups()` and keeps auto-save false. `apply_controlled_page_naming()` excludes manual/deleted slides from candidate mutation, so one in-memory integration fixture can verify candidate groups, unknown pending, manual protection, and the unchanged group schema without any formal data.
- GREEN design result: `fixed_labels_by_role` contains only unique persisted fixed labels; `space_terms` is assembled from persisted suffixes plus controlled aliases; title matches use earliest evidence; analysis role requires confidence at least 0.8; candidate lookup never synthesizes a label.
- Canonical recognition input now includes explicit `title/title_lines`, preventing different title evidence from sharing an input hash. The group response fields are unchanged.
- Joint regression exposed a context leak: when only `客厅` is persisted, an unrecognized `MASTER BEDROOM` heading does not reset `current_space`, so the next render is incorrectly mapped back to `效果图页-客厅`. Space-boundary recognition must be broader than persisted candidate mappings.
- Refined invariant: controlled aliases and explicit unknown room headings may establish/reset context, but candidate lookup remains exclusively in persisted `labels_by_role_space` or a unique persisted fixed label.
- Boundary RED: after a persisted `LIVING ROOM` collage, `STUDY ROOM` incorrectly inherited `客厅` and produced `方案拼贴-客厅`.
- Boundary GREEN: all controlled aliases are available for context detection; persisted suffixes extend that directory; explicit unknown room/房/室 headings create a non-candidate boundary. Candidate lookup remains unchanged and persisted-only.
- Final safety review: no candidate path constructs a label; ambiguous fixed-role labels remain unavailable; manual/deleted protection and `automatic_saving_enabled=false` remain in the existing server adapter; the group API field set is unchanged.

## 2026-07-30 Task 5 atomic group-save integration

- `save_manual_page_name()` already validates the selected existing prefix/suffix, marks one slide as manual, clears system candidate metadata, and records trusted manual memory.
- The existing recognition POST route already performs read/recognize/write under `LIBRARY_WRITE_LOCK`; the new group-save route can use the same lock and one library write.
- Group save must validate batch, group, and selected name before mutating any slide. Deleted or newly manual members are skipped, while unchanged members are delegated to `save_manual_page_name()` and removed from the pending group.
- Existing Python tests exercise page-name business functions directly and do not currently instantiate the HTTP handler. Task 5 will keep the core behavior in pure-function tests and add a lightweight handler test with in-memory library/read/write doubles for route/status coverage.
- Task 5 RED: importing the new tests fails with `ImportError: cannot import name 'PageNameRecognitionConflict' from server`; this is the expected missing-interface failure before implementation.
- Task 5 GREEN contract: `save_page_name_group(library, project, group_id, payload)` validates `expected_batch_id` and the existing page-name prefix before mutation, skips deleted/manual members, applies one user-selected name to unchanged members, updates remaining group membership, and keeps auto-save disabled. POST `/api/projects/{project_id}/page-name-groups/{group_id}` uses `LIBRARY_WRITE_LOCK`, writes once on success, and maps stale groups to 409, missing projects to 404, and invalid input to 400.

## 2026-07-30 Task 6 import-time grouping

- `apply_import_page_naming()` is still the legacy strict-label/count path; it reuses exact memory labels but does not return `batch_id`, `input_sha256`, `groups`, or `automatic_saving_enabled`.
- Existing import tests cover no synthesized names and strict source labels. New RED coverage will require the structured response, stable pending groups, no prefix/memory creation, and byte-stable reruns while preserving the single import call/write boundary.
- Task 6 GREEN contract: `apply_import_page_naming()` preserves `classification_analysis` across reruns, delegates recognition/grouping to `apply_controlled_page_naming()`, translates trusted/system sources to import-specific markers, and keeps `automatic_saving_enabled=false`; importer still performs one call before its single `write_library()`.

## 2026-07-30 Task 7 strict evaluation adapter

- `page_recognition_evaluation.py` already owns explicit policy validation, canonical gold/prediction/policy hashes, raw `Fraction` gate comparisons, trusted gold `target_state.manual_classification`, and non-canonical JSON hard failures. Task 7 must not duplicate thresholds or introduce defaults.
- The adapter should consume structured decisions/groups, emit only the existing prediction schema (`auto-save` with complete persisted label or explicit `pending`), and force `automatic_saving_enabled=false` in its report path.
- Task 7 RED: importing `evaluate_structured_page_predictions` fails because the adapter interface is not defined; this is the expected pre-implementation failure.
- Adapter debugging root cause: the new converter calls `copy.deepcopy()` but `page_recognition_evaluation.py` imported no `copy`; the stack trace reproduced this exact `NameError` in all three auto-decision tests. `server.py` already uses the standard-library pattern.
- Task 7 GREEN contract: `evaluate_structured_page_predictions(gold_set, project, policy)` delegates to the existing explicit-policy gate, emits canonical predictions, exposes `structured_batch_id`/`structured_input_sha256`, and forces structured schema/source/evidence/registered-full-name failures into `hard_failures` with `gate_passed=false`.

## 2026-07-30 Task 8 API handoff

The backend recognition response returned by `POST /api/projects/{project_id}/page-name-recognition` and the import adapter has this stable result shape (the route also returns the project):

```json
{
  "memory": 0,
  "candidate": 0,
  "pending": 0,
  "skipped": 0,
  "batch_id": "page-structure-<sha256-prefix>",
  "input_sha256": "<64 lowercase hex>",
  "automatic_saving_enabled": false,
  "groups": []
}
```

The atomic user action is `POST /api/projects/{project_id}/page-name-groups/{group_id}` with:

```json
{
  "expected_batch_id": "page-structure-<sha256-prefix>",
  "prefix_id": "accessory-analysis",
  "suffix": "客厅"
}
```

The route validates the existing prefix and batch under `LIBRARY_WRITE_LOCK`, applies the name once to unchanged members, skips manual/deleted members, writes once on success, and returns 409/404/400 for stale group, missing project, or invalid input respectively. No system-only route creates a page type or classification memory.

Final verification evidence: Python 158/158, focused structured evaluation 24/24, Tasks 4-6 recognition suite 50/50, all Node regressions 5/5, Python/JavaScript syntax checks, CLI hash check, and `git diff --check` passed. Automatic saving and production policy remain disabled; formal `workspace_data` was not read or modified.

## 2026-07-30 Regression: same-project page memory content reuse

- Root cause from isolated evidence: `apply_page_classification_memory()` excludes the target project in position matching, but its content `ranked` comprehension iterates over all memory records without the same `project_id` exclusion.
- The regression fixture will put an exact-match `封底` memory record from the target project before a valid cross-project `故事线-主题` record. Expected behavior is cross-project reuse; the target project record must never be selected by content matching.
- TDD RED: the focused test fails with actual `封底` versus expected cross-project `故事线-主题`, confirming the content branch is the faulty path rather than fixture setup.
- TDD GREEN: content ranking now excludes memory records whose `project_id` equals the target project, matching the existing position branch; the focused regression and full recognition pipeline both pass while cross-project reuse remains intact.

## 2026-07-30 结构化页面分类实施基线

- 已确认设计：`docs/superpowers/specs/2026-07-30-structured-page-classification-design.md`。
- 已确认实施计划：`docs/superpowers/plans/2026-07-30-structured-page-classification-plan.md`，严格执行 Tasks 1-8。
- 00 通过双父追加提交 `5e4b430` 修复分支历史；当前 Task 20 同时包含旧 Task 20 与 `main@be02547`，文件树等于 main。
- 第一版只生成已有完整名称候选和稳定待确认组；`automatic_saving_enabled` 固定为 false。
- Task 80 负责共享前端生产文件；Task 20 只记录稳定 API 契约。
- Task 4 接入点位于现有 `apply_controlled_page_naming()`、`recognize_existing_project_page_names()`、`apply_import_page_naming()` 和 `remember_manual_classification()`；现有页面识别 POST 路由已受 `LIBRARY_WRITE_LOCK` 保护。
- 旧重识别结果只返回计数并直接挂单页候选；尚无稳定 batch/input hash、项目级 public groups 或 disabled-auto-save 字段。
- 旧集成测试精确断言 `{"memory", "candidate", "pending", "skipped"}`，Task 4 需要有意升级该公共结果契约并同步测试。
- 人工记忆目前保存 label/text/features/prefix/suffix；结构证据必须从人工保存页本身重算并校验，不能复制 `classification_candidate`。

## 2026-07-29 Task 20 page preview and retention-role contract

- The stored-page card no longer needs a visible "查看页面与图片" action. The preview itself is the entry point; non-deleted previews expose `data-slide-preview`, `role="button"`, keyboard Enter/Space handling, and call the existing `openSlideEditor` path. Deleted-page previews remain non-interactive so restoring a page remains an explicit action.
- `server.page_classification_role(slide_or_classification)` is a read-only contract for downstream material filtering. It returns one of `effect`, `cover`, `classified`, `project-info`, or `pending`.
- `effect` is reserved for the existing effect-page key/prefix; `cover` covers both cover and back-cover; a confirmed full name with a detail suffix is `classified`; any other confirmed page name without a detail suffix is `project-info`; placeholders are `pending`.
- Task 30 should consume this helper when deciding what to keep in the material library. Task 20 does not modify asset extraction, filtering, or formal `workspace_data`.

## 2026-07-28 启动核对

- 治理文档为任务 20 固定了分支 `task/20-page-recognition` 和工作区 `.worktrees/20-page-recognition`。
- 功能任务只能更新自己的 scoped planning；根目录三份 planning 记录属于 00。
- 正式 `workspace_data`、发布与最终数据写入由 00 管理，任务 20 禁止触碰。
- 人工保存分类的优先级最高，后续识别和迁移不得覆盖。
- `.worktrees/` 已由根目录 `.gitignore` 的 `/.worktrees/` 规则排除。
- `main` 在创建时干净，存在 `baseline-2026-07-28` 标签。
- 工作区从提交 `079e6a63e8b33a0a77d1e426ba585539500f450e` 创建。

## Scope

- 包含：页面类型 XXX、细节类型 YYY、既有分页命名复用、置信度、黄金评测集、精确识别自动保存、待确认降级、人工优先、分类记忆。
- 排除：图片素材分类、最终 PPT 导出、正式数据变更。

## 全局交接中与任务 20 直接相关的事实

- 当前产品仍采用“系统预填 + 用户保存”；高置信结果自动保存尚未实施。
- 自动保存的既定方向是精度优先于覆盖率，建议使用独立来源 `system-auto`，不得伪装为人工确认。
- 应先从用户已确认页面建立黄金评测集，重点衡量错误自动保存率、页面类型精确率和细节类型精确率，再确定门槛。
- 已有能力包括：人工分类不进入识别候选、JSON 解析容错与一次短提示重试、失败降级“待确认/其他”、本地输出上限 160。
- 修复后的 5 张本地识别批次为 5/5 正常 JSON、0 硬错误、0 fallback；该结果只证明该小批次协议稳定，不足以直接制定自动保存阈值。
- 受控分页命名、第二个 PPT 复用已有页面分类体系、分类常驻控件和分类记忆已有实现记录，任务 20 应复用现有命名/记忆接口。
- 全局 `task_plan.md` 同时保留“已保存页面折叠分类控件完成”和较旧的“进行中”段落；后续以最新交接、代码和回归测试为准，避免依据旧状态重复实现。

## Risks

- 自动保存若仅依赖模型置信表述而无黄金集校准，可能把错误长期写入记忆。
- 既有持久数据曾无法区分模型、记忆复用和后续人工保存来源；来源可追溯性是自动保存前置条件。
- Python 默认运行时损坏；后续测试需从项目记录或环境变量定位已验证运行时，不能重复调用损坏解释器。

## 既有分页命名与记忆记录

- 自动分页只能使用人工建立的页面名称；匹配不到时保留“待确认”，系统不得创建或恢复新的 XXX。
- 用户可新增/重命名 XXX，重命名需全局同步；系统只读使用，稳定类目 ID 用于同步安全。
- 已有 7 个 XXX：封面、封底、故事线、软装方案拼贴、饰品分析、家具品牌分析与细节、效果图页。
- 封面、封底、效果图页是允许无连字符的固定例外；其余正式名称采用 `XXX-YYY`。
- 既有候选设计记录要求前缀唯一、置信度至少 0.80 且 YYY 有页面内容依据；该旧阈值只能作为待评测假设，不能直接作为自动保存阈值。
- 导入链路先通用分类再应用记忆；历史缺陷是记忆未命中时未清除通用名称，后续已通过受控命名设计收口。
- 分类保存会写入长期记忆；候选只用于预填，人工保存后应刷新资料库使新 YYY 立即可选。
- 项目测试运行时曾由 `$env:PYTHON_BIN` 提供，后续应先验证该路径或使用 Codex 打包运行时。

## 代码入口初核

- 后端相关入口位于 `server.py`：`normalize_page_name_prefixes`、`validate_page_name`、`apply_page_classification_memory`、`apply_controlled_page_naming`、`save_manual_page_name`、候选通过/驳回和 XXX 新增/重命名。
- `test_recognition_pipeline.py` 已覆盖：未命中通用名降级待确认、候选不写正式分类/记忆、人工页不覆盖、保存后写记忆、同页数位置继承、异页数不强制继承。
- 前端 `web/app.js` 通过 `pageNamePrefixes`、`pageClassificationMemory`、`splitPageName`、`pageNameSuffixes`、`pageNameEditorHtml` 和 `saveSlidePageName` 复用 XXX/YYY 与长期记忆。
- 待确认页可用 `classification_candidate` 预填；已有正式分类时优先展示正式值。
- 当前保存路径由用户点击触发，提交 `{classification: {prefix_id, suffix}}`；未发现 `system-auto` / `system_auto` 来源实现。
- `test_page_naming_ui.js` 已覆盖人工正式值高于候选预填、已保存折叠、待确认常驻、XXX/YYY 文案与注册表校验。

## 后端行为复核

- `normalize_page_name_prefixes()` 从已有注册表或人工 `classification_memory` 初始化稳定 XXX；无有效记录时才使用内置默认 XXX。
- `validate_page_name()` 只接受已登记 `prefix_id` 或可解析的已登记 label；非固定例外必须有 YYY。系统没有通过该函数创建 XXX 的路径。
- `create_page_name_prefix()` 与 `rename_page_name_prefix()` 是用户管理入口；重命名会同步页面、候选、分页记忆和素材 `page_types`。
- `apply_controlled_page_naming()` 跳过删除页和 `manual_classification` 页；其余页面先清为 `待确认 / controlled`，再尝试记忆或候选，符合人工优先与不确定降级。
- 同页数同页码的人工记忆复用为 `source=memory`、置信度 0.99；内容记忆阈值为“有文字时 score>=0.62 且 token_overlap>=0.5，否则 score>=0.86”。
- `infer_page_name_candidate()` 只在唯一 XXX、中文证据、合格 YYY 和置信度至少 0.80 时生成 `source=system-candidate`；歧义或不足返回 `None`。
- 已存在 label 的人工记忆可把同名候选提升为 `source=memory-label`；否则候选仍非正式分类，不写记忆。
- `save_manual_page_name()` 固定写 `source=manual`、置信度 1.0、`manual_classification=True`，清除候选和记忆匹配元数据，然后写入分类记忆。
- 当前 0.80、0.62/0.86 和 0.99 是规则常量/派生值，尚无黄金评测集校准证据；自动保存门槛不能直接照搬。

## 接口与导入链路

- PPT 导入构建项目后、插入资料库前调用 `apply_controlled_page_naming()`，随后一次写入项目与素材。
- 页面 `PATCH /api/projects/{id}/slides/{number}` 的普通分类保存路径一律调用 `save_manual_page_name()`；候选 approve/reject 是兼容分支。
- 因此未来系统自动保存不能直接调用当前普通 PATCH 并标记为人工，必须进入受控服务函数/API，明确 `source=system-auto` 并保留证据。
- XXX 新增/重命名分别由 POST/PATCH 接口触发并写入；未发现识别流程自行调用 `create_page_name_prefix()`。
- 页面保存后还会更新效果图页素材路由、项目计数和组合来源；未来自动保存若改变正式页面类别，需要评估这些既有下游副作用，但不扩大到图片素材分类实现。

## 初判、记忆与并发风险

- `classify_slide()` 是关键词命中 + 图片数量回退规则；返回的 0.35/0.48/0.58 及规则置信度是启发式常量，不是校准概率。
- `page_memory_features()` 使用风格、中文/英文文字 token、图片数和布局元素种类；内容记忆相似度也是手工权重。
- `remember_manual_classification()` 以 `project_id:slide_number` 为 ID 覆盖同页记录，保存 label、文字样本、特征和时间；总量上限 1000。
- 现有回归明确覆盖：低质量通用名不保留、候选不成为正式分类、不写记忆、人工页不覆盖、保存/通过后才写记忆、异页数不强制按页码继承。
- `write_library()` 使用临时文件替换并有写锁，但读取、判定、修改发生在锁外；若将来后台系统自动保存与人工保存并发，旧副本可能在最终写入时覆盖更新。自动保存必须在提交临界区重新检查人工状态或采用版本条件，不能只在识别开始时检查。
- 页面写入锁当前还专门合并“图片人工复核字段”，未见对页面人工分类的同类合并保护；这是任务 20 的并发设计风险，不代表当前已发生数据损坏。

## 前端复核

- XXX 下拉来自 `page_name_prefixes`；YYY 下拉从 `classification_memory` 按 `prefix_id` 去重聚合，复用了现有命名与记忆体系。
- 待确认页优先用 `classification_candidate` 预填；存在正式分类时永远优先正式 label，符合人工/正式结果优先。
- 用户选择 XXX/YYY 或输入新 YYY 不会自动落盘；只在点击“保存分类”或输入框回车时调用页面 PATCH。
- 保存成功后先应用单页响应，再尝试刷新完整资料库以更新 YYY 记忆选项；刷新失败不把已经成功的保存误报为失败。
- `pageNameStatus()` 目前仅按 label 是否为待确认判断“已保存”，不区分 `manual`、`memory` 或未来 `system-auto`。
- 页面卡片当前不展示页面分类置信度、识别证据或来源。自动保存若实施，至少需要在数据/审计层可追溯；是否扩展可见 UI 等待具体命令。

## 术语与测试边界

- 任务 20 的页面类型 XXX 是 `page_name_prefixes`，细节类型 YYY 来自受控 label/`classification_memory`。
- `CATEGORY_RULES` 的 render/divider/theme/plan/background/story/accessory/furniture 是导入时内部分析键，不是用户 XXX 注册表。
- `ASSET_PAGE_TYPES` 和素材 `page_types` 属于图片适用页面/素材分类链路，本任务不负责其识别实现；只需保证 XXX 重命名既有同步行为不被破坏。
- 当前 Node 测试验证了候选仍显示“待确认”、正式人工值高于候选、YYY 去重复用、固定例外、折叠状态和 XXX 管理无删除入口。
- 当前 Node 测试未覆盖 `system-auto` 的来源/置信度/证据展示；Python 测试也没有黄金评测集、阈值校准、自动保存或人工与自动并发竞争用例。

## 验证运行时

- 可用 Python 为 `$env:PYTHON_BIN` 指向的 Codex 打包 Python 3.12.13。
- 当前 PowerShell PATH 中没有 `node`；需使用 Codex 打包依赖路径运行 Node 回归。

## 第一阶段设计约束

- 黄金标准必须同时满足 `manual_classification=True`、正式分类来源为人工、label 可由已登记 XXX/YYY 完整解析；系统候选、系统预填、待确认、记忆复用和未来自动结果均不能作为 gold。
- 评测输入与正式资料库解耦；00 以后只需生成符合契约的脱敏 JSON，任务 20 工具不读取 `workspace_data`。
- 预测决策只模拟 `auto-save` 或 `pending`，不调用现有页面 PATCH，不写资料库。
- 指标分母必须明确：XXX/YYY/完整名称精确率针对模拟自动保存集合；覆盖率和待确认率针对全部有效 gold 样本；错误自动保存率针对模拟自动保存集合；人工分类覆盖风险统计任何命中人工保护状态的自动保存企图。
- 门禁阈值不能复用当前启发式置信度常量。最稳妥方案是要求调用方显式提供完整 policy，缺失阈值直接 fail-closed，不使用隐藏默认值。

## 00 已批准的 policy 规则

- 只接受 00 审核过的显式 policy 对象或策略文件；评测函数内部没有业务默认值。
- 必填：策略版本、最小黄金样本数、最小自动保存样本数、XXX/YYY/完整名称最低精确率、最大错误自动保存率。
- 缺字段、非法字段、未知策略版本、相关分母为 0、样本不足均直接门禁失败。
- 人工分类覆盖企图必须为 0，是不可配置硬门禁。
- 未知 XXX、结构不完整和无法结构化结果必须保持待确认，也是不可配置硬门禁。
- 单元测试 policy 必须显式标记为测试策略，不能成为正式阈值。
- 当前没有生产 policy，评测工具完成后自动保存仍关闭；实际阈值由 00 基于首轮人工黄金集统计制定。
- 报告必须内嵌完整 policy、策略版本和规范化 JSON 的 SHA-256，保证可复现。

## 第一阶段实现审查

- 新模块不导入 `server.py`，不引用 `workspace_data`、`write_library`、页面 PATCH 或现有 0.80/0.62/0.86 启发式阈值。
- 六项业务阈值只从显式 policy 读取；模块内常量仅定义契约版本和必填字段名称。
- 首轮 GREEN 后发现异常 policy 含 NaN/Infinity 时，校验会失败但原始对象可能让 JSON 报告无法序列化；需用新增失败测试锁定严格 JSON fail-closed 行为。
- 补充 RED/GREEN 已完成：非有限值增加 `policy:not_canonical_json`，policy 哈希为 `null`，报告将 NaN/Infinity 转成明确字符串标记并保持严格 JSON 可输出；合法 policy 哈希不变。

## 第一阶段最终结论

- 工具只模拟 `auto-save` / `pending` 并输出门禁报告，任何报告都固定 `automatic_saving_enabled=false`。
- 测试 policy 显式标记 `policy_scope=test`、`reviewed_by=test-fixture` 和 `policy_id=unit-test-only`，不能作为生产阈值。
- 当前没有生产 policy，系统没有新增 `system-auto` 写入路径，也没有改变网页或现有 API。
- 正式黄金集仍须由 00 从已验证备份中受控、脱敏生成；任务 20 未读取或复制正式 `workspace_data`。
- 下一阶段应先由 00 生成首轮黄金集并运行统计，再由 00 决定生产 policy；不能由本工具猜测阈值。

## 00 首轮验收问题核对

- `target_manual_classification` 当前位于 predictions，属于不可信自报，必须改为 gold sample 的 `target_state.manual_classification`。
- 报告当前只有 policy 哈希，无法证明同 dataset ID 下的 gold/predictions 内容未变化。
- `_compute_metrics()` 会把比率舍入到 12 位，`_apply_metric_gates()` 随后比较舍入值；边界值可被错误放行或拒绝。
- `_validated_prefixes()` 当前只要求非空字符串和布尔字段，没有复用正式 XXX 的保留名与连字符禁令。
- gold/prediction 的普通 YYY 当前只要求非空，`待确认`、`其他`、`未知`、`其他/待确认` 会被当成合法正式 YYY。

## 00 首轮验收返工结果

- gold sample 新增可信 `target_state.manual_classification`；prediction 不再提供人工状态，旧自报字段不能改变判断。
- 报告在保留 `gold_dataset_id` 的同时新增完整 `gold_sha256` 和 `predictions_sha256`。
- 展示指标仍舍入 12 位；门禁使用原始计数/分母构造 `Fraction` 精确比较 policy。
- XXX 注册表拒绝空白、保留名和连字符，与正式分页规则一致。
- 普通 XXX 的 gold/prediction YYY 均拒绝待确认/其他/未知类保留值；固定名称空 YYY 保持合法。
- staged 交付集合固定为 10 个文件；没有网页、API、`server.py`、正式数据、依赖、生成目录或受保护路径。

## 00 二次验收新增 P1

- `canonical_json(..., allow_nan=False)` 会让 gold/predictions 的非有限值哈希返回 `null`，但当前评测函数没有据此产生 hard failure，可能仍 `gate_passed=true`。
- Python 标准库 `json.loads()` 默认接受 NaN、Infinity、-Infinity，当前 `_load_json()` 没有使用 `parse_constant` 拒绝它们。
- 最小修复边界：内存 API 对 `gold_sha256` / `predictions_sha256` 为 null 分别产生稳定 hard failure；文件入口用严格 parser 返回对应 `input:<label>:invalid_json`。

## 00 二次验收返工结果

- 内存 API 先计算完整 gold/predictions canonical 哈希；任一为 null 时加入对应 `not_canonical_json` hard failure。
- `_load_json()` 使用 `parse_constant` 拒绝 NaN、Infinity、-Infinity，并统一映射为对应输入的 `invalid_json`。
- 自动保存仍固定关闭；没有改网页、API、`server.py`、依赖、正式数据或生产 policy。
- staged 交付仍严格为原 10 个文件；没有新增交付路径。

## 2026-07-29 用户可见简称路由

- 路由 `route-40-20-20260729-001` 由 Task 40 一跳直达 Task 20；原始需求是“XXX YYY 这种内部简称不需要出现”。
- 00 已将当前 worktree 修正为 `task/20-page-recognition@e718433`，并授权恢复该路由。
- 截图显示分页分类编辑器的“选择页面类型（XXX）”“选择已有细节类型（YYY）”和细节类型输入提示。
- 首轮检索确认可见简称位于 `web/app.js` 的下拉占位、输入提示、校验信息、管理弹窗、按钮、说明文字和 ARIA 标签。
- 内部 `XXX-YYY` 命名格式属于分类规则，必须保留；本次只把面向用户的术语改为“页面类型”“细节类型”等自然语言。
- 不修改正式 `workspace_data`、后端/API、依赖、分类规则或自动保存行为。
- 现有 `test_page_naming_ui.js` 已覆盖分类 payload、既有名称拆分和编辑器/管理弹窗；本轮在同一测试中补充渲染结果与前端脚本的可见简称禁用断言。
- `web/app.js` 的首轮命中共覆盖：2 条校验提示、3 个编辑控件提示/标签、管理弹窗及行说明、页面入口按钮、固定名称提示和重命名确认。
- 修改后扫描整个 `web/`，`XXX|YYY` 命中为 0；没有其他网页文件遗留内部简称。
- 仓库当前共有 5 个 Node 回归脚本；由于 `web/app.js` 是共享入口，本轮全部运行，而不只运行分页命名目标测试。

## 2026-07-29 A332-CCD 导入前识别准备

- 00 指定目标：`project_id=177dfe7f1f994464822c752d61f193d0`，当前 `storage=pending`、`assets=0`；本任务不读取该项目或任何正式 `workspace_data`。
- Task 20 将复用正式库中已有 `page_name_prefixes`、`classification_memory` 和已保存页面名称；不会调用页面类型新增或重命名入口。
- 初核受控路径：`apply_controlled_page_naming()` 先保留人工分类，再应用记忆；无法匹配则落为“待确认”，候选仅写入 `classification_candidate`，不成为正式分类或记忆。
- 页面类型新增仅能通过人工管理函数 `create_page_name_prefix()` 及其 API 路径触发，不属于导入/受控识别路径。
- 针对 PPT 导入，实际应走 `apply_import_page_naming()`：该函数仅接受已持久化的完整页面名称；即使页面类型已存在而细节类型为新值，仍会落为“待确认”。
- 导入路径会跳过已人工分类或已删除页面；按页码复用仅在源、目标页数完全一致时发生，页数不一致不会强制继承。
- 现有测试覆盖：导入复用已有完整名称、拒绝模型新名称和新细节名称、候选不转正式分类、人工页不覆盖，以及人工审核后才写入记忆。
- 调用点确认：PPT 导入在 `server.py` 的导入处理流程中，于正式写库前调用 `apply_import_page_naming()`；该调用后才插入项目、合并素材与 `write_library()`。
- 只读准备验证：`test_recognition_pipeline.py` 通过，31 项覆盖分页导入与分类记忆契约。

## 2026-07-29 A332 已导入项目只读评估

- 00 报告 A332 当前为 67 页：10 页已有页面类型、57 页待确认，`storage=pending`；本任务不读取项目内容或正式数据核验该计数。
- `apply_controlled_page_naming()` 会重置非人工页面分类、清理既有候选并写入记忆命中或新候选；`apply_page_classification_memory()` 也会直接写入传入项目对象。因此二者不能直接对正式项目对象作为只读评估调用。
- 两个函数在 `copy.deepcopy(library/project)` 的隔离副本上可以产生推演结果，但当前没有“项目分页命名 dry-run”服务端 API、CLI 或网页入口；不能把这种内部函数调用当作用户可用的现有能力。
- 已有网页“补识别本页/整套识别”接口属于图片素材识别，不能用于重新评估页面类型、细节类型或分页记忆。
- 调用点核对显示 `apply_controlled_page_naming()` 目前没有项目级生产调用；PPT 导入只调用严格的 `apply_import_page_naming()`，而图片识别 API 只排队素材识别任务。
- 对 A332 的现有 10 页结果不可直接持久化调用 `apply_controlled_page_naming()`：该函数仅跳过 `manual_classification=True` 的页面，其他 `import-memory` 页面会先被重置为待确认，故不满足现有分类保护。
- A332 当前 `storage=pending` 时，网页现有的整套/单页识别 API 还会以“只学习排版，不保存图片”拒绝；即使可调用，它也不生成分页名称候选。
- 最小后续方案（需 00 立项）：新增受控的只读分页预览端点，内部只对深拷贝的库与目标项目运行候选推演，返回 `memory/candidate/pending` 统计及逐页建议，禁止 `write_library()`；前端将结果作为临时预览展示，只有用户逐页人工保存才复用既有保存 API 和记忆写入。该方案涉及 Task 20 与 Task 80，须由 00 协调。

## 2026-07-29 已导入项目页面类型识别实施

- 用户已确认新增功能，按钮文案固定为“识别页面类型”。
- 后端需要专用项目级分页识别入口，不能复用 `/recognize/local|cloud` 图片素材接口，也不能检查/依赖 `storage_mode`。
- 实施函数必须从导入时保留的 `classification_analysis` 读取初始识别依据，避免把已有 `import-controlled` 待确认值当作新的模型分析。
- 正式写入仅限已有 `classification_memory` 或已持久化完整名称命中的页面；候选保持 `review_state=pending`，不会成为正式分类或分类记忆。
- 需要跳过 `manual_classification=True` 与 `deleted=True` 页面；普通 `import-memory` 页面允许重新按当前记忆推演。
- 已实现高置信完整分析标签直通既有记忆：当 `classification_analysis.label` 已存在于 `classification_memory` 且置信度至少 0.8 时，验证完整名称后写入 `memory-label`；否则才尝试生成待审核候选。
- 最终实现保留人工/删除页、复用既有前缀和记忆、候选不写记忆、独立于图片识别和 storage mode；按钮在同一项目内防重复并显示进行中/完成/失败状态。

## 2026-07-30 Controlled acceptance: precision correction

- Controlled acceptance produced three valid fixed-label render candidates and three false accessory candidates; Task 20 does not read the formal data used for that acceptance.
- Root cause 1: candidate selection currently treats `_analysis_role()` exactly like an explicit title/manual-alias role, so a legacy `classification_analysis.key=accessory` can nominate a persisted label without title-role evidence.
- Root cause 2: explicit entrance/circulation/storage/balcony headings are not all recognized as space boundaries, allowing the prior persisted space to leak into a later page.
- Required invariant: analysis-derived role remains available only as a pending-group hint; candidate emission requires explicit title/manual-alias role evidence. Explicit render headings may still use the unique persisted fixed label.
- Required boundary terms: `玄关/入口/走道/过道/门厅/储物间/阳台` and `entrance/hallway/corridor/storage/balcony`; an unpersisted boundary clears inherited space and cannot create a new label.
- Formal service health/hash information is owned by 00 and is not used as test input. This task will use only sanitized in-memory fixtures.
