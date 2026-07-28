# Findings

## Final verification (2026-07-29)

- `/api/health` returned 200 and `/api/library` returned the A332 project; the initial browser `0` counters were a short loading state, not missing data.
- DOM smoke evidence confirms the integrated button is present in the running service and is not duplicated or disabled.
- This check only navigated and inspected the UI. It did not trigger page recognition, classification memory writes, image recognition, or formal data changes.
- The failed Python command is an environment-launch issue, not an assertion result; use an alternate interpreter launcher and report any remaining limitation explicitly.
- The project shell lacks `pytest` and `node` on PATH, but the bundled runtimes provide the required executables; no dependency installation was needed.

- Task 20 已按新治理协议将跨任务需求交回 00，未开始识别或修改。
- 当前需要先确认新方案是否已经导入，避免重复导入或误识别旧项目。
- 用户已通过截图纠正目标：`A332-CCD意式青色轻奢别墅大平层样板房软装方案模板素材_1_.pptx`。
- API 只读确认：project_id=`177dfe7f1f994464822c752d61f193d0`，67 页，storage=`pending`，assets=0；另一个 HWCD 项目不是本次目标。
- 已向 Task 10 请求导入前置状态核对，向 Task 20 请求页面识别路径准备；两者均禁止正式数据写入，等待 00 协调。
- Task 10 只读确认：A332 有 67 页、513 个关联素材，但 `storage_mode=pending`、`assets_saved=false`、项目图片计数为 0、无活动识别任务。
- 识别前必须选择“保存图片并分类（assets）”；选择“学习模板（template）”会被服务端拒绝图片识别。Task 10 未替用户选择或写正式资料库。
- 当前唯一待用户确认项：是否将 A332 保存为图片资料并分类。
- 用户已澄清目标是页面类型识别，不是图片素材识别；因此不需要先选择“保存图片并分类”。
- 只读页面字段确认：A332 导入时已复用既有页面命名记忆，前 7 页已有页面类型，第 8 页为“待确认”；当前 storage 仍为 pending，未写入图片资料。
- 全量只读统计：A332 共 67 页，已有类型 10 页，待确认 57 页（页码 8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,26,27,28,29,30,31,32,33,34,35,36,38,39,40,41,42,43,44,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67）。
- 代码只读核对：`apply_import_page_naming()` 只在导入写库路径调用；当前未找到对已导入项目重新运行页面识别的独立 API/UI 操作。
- 已向 Task 20 追加只读确认：能否安全复用现有 `apply_controlled_page_naming()` 对 A332 做评估；未授权正式写入。
- Task 20 只读结论：`apply_controlled_page_naming()` 和 `apply_page_classification_memory()` 会修改传入对象；当前没有对已导入项目重新识别的 dry-run API，网页“补识别本页/整套识别”属于图片素材识别，不是页面类型识别。
- A332 页面类型识别已在导入时完成：67 页中 10 页已有类型，57 页为“待确认”；未创建新页面类型，未写入分类记忆，未执行图片识别。
- 最终只读验证：正式 `library.json` SHA-256 仍为 `93B2E1F4C3C1AFF8A24CF52A2BA6329D4C5FB388470E0B2A4DCC76093847863E`，健康接口 200。
- 重启前发现当前哈希 `9DBEE02642E5EA8DB893BF52175063239F35F7EF725E59A2F9DFEFF02D7192DC`；与 I 盘 `93B2…` 快照结构化比对确认：项目 2→2、素材 787→787，A332 由 pending 变 assets、保存 511 张图片，页面分类字段 0 处变化。
- Task 20 已合入 `main`，合并提交为 `0d62d55`；目标相关测试 32/32、Node 页面命名、Python 编译和 JS 语法均通过。
