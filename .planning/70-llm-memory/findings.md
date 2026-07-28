# 70 大语言模型操作与长期记忆：发现记录

## 已确认的项目约束

- 70 任务使用独立分支/worktree；只能在本任务 worktree 内工作。
- 只有 00 具备合并、正式数据写入和发布权限。
- 模型后续可作为操作与识别层，但只能调用受控 API，不能直接修改数据库。
- 操作记忆、页面分类记忆、人工确认记忆必须分层并可追溯。
- 精度优先于自动化覆盖率；不确定结果保留为“待确认/其他”，不能丢失图片结果。
- 当前版本仍是“系统预填 + 用户保存”；自动保存和模型接入尚未实施。
- 人工分类/用户后续修改具有最高优先级，识别结果不得覆盖。

## 交接中的相关风险提示

- 识别解析层应保留原始响应并具备容错/降级；模型输出协议曾出现不稳定记录。
- 真实数据、日志、缓存和凭据不应进入 Git 或本任务规划记录。
- 正式数据迁移、恢复、清理只能由 00 执行。

## 待核查代码范围

- 操作接口与路由/服务入口
- 分类记忆、人工确认与优先级字段
- 用户确认记录与可追溯来源标记
- 服务边界、内存副本/正式数据隔离和启动迁移入口

## 已核对的代码证据

- `server.py:1841` 的 `remember_manual_classification` 把页面人工分类写入 `classification_memory`，保存页面特征、标签、项目/页码和时间；`save_manual_page_name` 先经过 `validate_page_name`，再标记 `manual_classification=True`。
- `server.py:1878` 的 `remember_manual_asset_classification` 使用图片 `content_hash` 写入 `asset_classification_memory`；`remembered_asset_result` 可复用该记录，置信度固定为 1.0。
- `server.py:1899` 的 `is_manual_saved_asset` 将 `classification_source` 为 `manual` 或 `manual-review` 且非 pending 的素材排除出识别候选，落实人工优先。
- `server.py:1962` 的页面记忆匹配仅对未删除、非人工页面运行；支持同页数同页码位置匹配和内容特征匹配，低于阈值时保持原状态。
- `server.py:2107` 的受控页面命名先把内部分析结果放入 `classification_analysis`，正式分类重置为“待确认”，再尝试记忆/候选；候选未审核不会直接成为人工记忆。
- `server.py:4000` 的本地识别调用外部本地视觉服务；JSON 解析失败最多短提示重试一次，仍失败降级为“待确认/其他”。本任务不得启用该真实调用。
- `server.py:4221` 的识别结果先写入 `recognition_draft` 和 `review_state=pending`；`server.py:4260` 的 `commit_recognition_draft` 才把草稿提交为 `manual-review` 并写入素材分类记忆。
- `server.py:4957` 的 `/api/assets/save-classification` 在无运行识别任务时批量提交待保存草稿，随后刷新计数、清理组合来源并调用 `write_library`；这是受控写入边界，模型不应绕过它。
- `server.py:4848` 起的 GET 路由将 `/api/library`、识别状态和任务状态作为读取面；POST 路由对分类保存、taxonomy 更新等写操作执行参数校验和识别任务冲突检查。

## 本轮工具错误

- 对 `test_*.py` 使用 Windows PowerShell 通配符的 `rg` 查询返回 `os error 123`；不影响代码读取，后续按具体文件名查询。

## 服务边界与用户确认记录证据

- `server.py:1721` 的 `read_library` 读取 `workspace_data/library.json` 后深拷贝返回，并补齐分类记忆、taxonomy 和页面类型；`server.py:1790` 的 `write_library` 使用进程内写锁、临时文件替换和 live review 字段合并。该边界属于正式数据写入，本任务只能观察，不能调用写入。
- `server.py:3799` 的 `ensure_local_worker` 会启动真实本地视觉服务并写入 `workspace_data/vision*.log`；`run_recognition_job` 读取正式库、执行识别并周期性 `write_library`。因此本任务禁止启动识别任务或真实模型。
- `server.py:3868` 的 `parse_model_json` 允许从纯 JSON、Markdown code fence 或嵌入 JSON 中解析字典；失败会抛出统一错误。`normalize_vision_result` 把未知类别降为“待确认/其他”，并限制置信度和 taxonomy 范围。
- 识别任务在运行期间通过 `VISION_LOCK` 阻止分类保存/分类选项修改；云端识别使用固定并发池，本地识别逐张处理，任务状态写入项目识别进度。
- 启动 `migrate_library()` 会检查 schema、修复/补齐素材字段和项目统计，并在变更时写正式库；该自动迁移也是 00 才能负责的正式数据动作，本任务不执行。
- `web/app.js` 的页面分类、页面类型重命名、图片分类保存和重新识别均由用户点击/确认触发；保存分类会调用后端 PATCH/POST，识别前有 `window.confirm`，没有“模型直接落库”的前端入口。
- 用户确认的可追溯字段目前包括：页面 `manual_classification`、`classification.source`/`classification_memory_id`，素材 `classification_source`、`review_state`、`recognition_draft`、`classified_at`、`classification_reason` 与 `content_hash` 记忆；自动识别结果在用户保存前只处于 pending 草稿。

## 现有测试证据

- `test_recognition_pipeline.py` 覆盖：人工分页候选审核后才写 `classification_memory`；拒绝/未匹配保持“待确认”；人工页面不被受控命名覆盖；人工保存素材不再进入识别候选；模型结果无法解析时显式降级为“待确认/其他”。
- `test_page_recognition_evaluation.py` 覆盖：gold 样本必须是人工来源；候选、待确认、来源不完整或人工覆盖尝试会 fail-closed；自动保存数量、待确认比例和人工覆盖风险均有门槛统计。
- 历史阅读阶段未执行测试；实现阶段已按 TDD 完成目标与完整验证。

## 2026-07-28 实现与验证

- 新增 `llm_control.py`，仅依赖 Python 标准库；AST 审计确认没有 `server.py`、文件、网络、数据库、socket 或 subprocess 调用。
- 新增 `test_llm_control.py`，以 TDD 先验证 RED（bundled Python 报 `ModuleNotFoundError`），再实现 GREEN。
- 受控操作白名单为 `recognize`、`confirm`、`set_preference`、`resolve`、`replay_audit`；越权操作和顶层路径/凭据/数据库字段被拒绝。
- `recognize` 永远写入 `system_evidence/pending_confirmation`；只有 `confirm` 写入 `human_confirmed/confirmed`；`operation_preference` 最低优先且默认不参与分类解析。
- 记忆值、证据和审计 payload 递归脱敏；回放只从内存追加事件重建解析结果，不产生文件日志。
- bundled Python 目标测试 4/4、完整 Python 回归 82/82；`py_compile server.py llm_control.py test_llm_control.py` 通过；Node `test_page_naming_ui.js`、`test_composition_export_ui.js`、`test_taxonomy_drag.js` 均通过；`git diff --check` 通过。
- `git status --short --branch` 仅显示本任务规划目录、新模块和新测试；无现有业务文件修改、无依赖变更、无正式数据变更。
- 最终验证重新执行：目标 Python 4/4、完整 Python 82/82、`py_compile` 通过、3 个 Node 回归通过、`git diff --check` 通过；AST 审计列出仅标准库导入且禁止调用集合为空。
