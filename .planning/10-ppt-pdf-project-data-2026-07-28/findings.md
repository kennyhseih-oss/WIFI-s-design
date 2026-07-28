# Findings

## 初始化发现

- 项目已有多个 `.planning` 独立作用域；本任务采用 `10-ppt-pdf-project-data-2026-07-28`，避免覆盖根部和其他线程记录。
- `planning-with-files` 会话恢复脚本未成功运行，原因是当前系统 Python 运行时初始化失败；后续必须用 Git 状态和现有记录交叉核验上下文。
- 当前尚未读取交接文件或相关代码，不对功能现状作推断。

## 工作区基线

- 当前 Git 状态为 detached HEAD：`## HEAD (no branch)`，未处于 `main`。
- 当前唯一可见未跟踪内容为本任务独立规划目录 `.planning/10-ppt-pdf-project-data-2026-07-28/`。
- 指定的 `handoff.md`、`task_plan.md`、`findings.md`、`progress.md` 均位于项目根目录。

## 交接结论（已用 UTF-8 复核）

- 交接治理边界明确：只有 00 可以合并、迁移正式数据和发布；本线程不得越权。
- 项目目标包含 PPT/PDF 导入、图片识别/分类、图库管理、模板学习、自动搭配与 PPT 导出。
- 交接列出的关键代码包括 `server.py`、`web/app.js`、`web/app.css` 及模板组合、导出 UI、分类拖拽相关测试。
- 根部 `task_plan.md` 是跨阶段长期记录，包含安全基线、识别可靠性、页面分类和未来自动保存方向；不能直接视为 10 任务的实施计划。
- 基线标签为 `baseline-2026-07-28`；主恢复点为 `I:\Codex镜像\codex临时文件\mur-design-baselines\20260728-032759`。
- 正式数据基线：备份 1,143/1,143 文件、2,138,573,393 字节、0 差异；启动迁移后记录为项目 2 个、素材 787 个、分页记忆 56 条。
- 测试明确使用内存副本，交接声称正式数据未写回；示例状态为图库 274 张、方案制作 3 页、模板页 10/37/49。
- 当前版本仍是“系统预填 + 用户保存”；高置信自动保存尚未实施，未知识别结果必须保留为“待确认/其他”。
- 根部 `task_plan.md` 记录第二个 PPT 导入后自动复用分类体系、刷新后状态核对均已完成，但该文件混合多个时间段，存在同一 UI 工作既标记完成又在后文标记进行中的陈旧段落，不能单独作为当前状态真源。
- 既有安全边界包括：不修改 `workspace_data` 业务内容、不启动新识别/生成批次、不改受保护目录、不新增依赖、不改公共接口。

## 根部 findings/progress 交叉结论

- 第二个 PPT 历史导入项目 ID 为 `177dfe7f1f994464822c752d61f193d0`，共 67 页；记录称 1-67 页 slide、67 张 PNG 和 67 张 JPG 预览均已落盘。
- 该项目历史快照已有 513 个素材条目关联，但项目汇总字段仍为 `asset_count=0`、`total_asset_count=0`、`assets_saved=false`、`storage_mode=pending`；记录判断为导入主体完成、保存收尾被刷新中断。
- 旧 49 条人工分页记忆属于旧项目；67 页新项目因页数不同没有走同页码继承，曾产生不受控的新名称，后续已实施受控分页命名与迁移。
- 根部记录后续状态曾变为 7 个 XXX、51 条分页记忆，并经过正式迁移；`handoff.md` 的最新基线则写为 56 条分页记忆。历史数字存在时间差，当前状态只能通过只读检查现有 `library.json` 核对。
- 长期记录输出体积较大且一次读取被工具截断；关键导入/项目数据结论已保留，下一阶段用关键词检索和代码入口补齐，避免依赖被截断段落。

## 相关代码定位

- 导入与项目数据核心均集中在 `server.py`；前端入口集中在 `web/app.js`。现有依赖已经支持 `.pptx`、`.pptm`、`.pdf`，本任务当前不需要新增依赖。
- `server.py` 的关键区域：PPTX 提取约 3197 行、PDF 提取约 3333 行、格式分派约 3420 行、storage mode 规范化约 3452 行、storage mode 写入约 3612 行、项目计数刷新约 4184 行、导入 POST 路由约 5655 行、storage-mode 路由约 5712 行。
- 新导入项目初始化为 `storage_mode="pending"`、`assets_saved=False` 且计数为 0；这与历史第二项目“素材已关联但计数仍为 0”的快照相符，说明导入与选择/完成储存方式是两个阶段。
- 前端通过 `/api/projects/{id}/storage-mode` 完成储存选择，并依赖 `assets_saved`、`storage_mode`、`asset_page_numbers` 判断项目是否可供图库/识别使用。

## 导入/储存实现细节

- `process_file()` 对 PPTX/PPTM 与 PDF 分别提取 `slides`、`assets` 和模板 profile；PPT/PDF 都在导入阶段生成页面分类与预览。
- `set_project_storage_mode(..., "assets")` 才写入 `asset_page_numbers`、`assets_saved=True`、`storage_mode="assets"`，随后刷新 `asset_count` 等汇总字段；因此 pending 时计数为 0 是设计行为。
- `set_project_storage_mode(..., "template")` 写入模板页、模板学习状态和 `storage_mode="template"`，但当前代码片段未显式清除既有 `assets_saved`/`asset_page_numbers`。若 UI 允许已保存图库项目切回模板，可能遗留图库计数或双重状态；需在收到 00 指令后用测试验证，当前不修改。
- `refresh_project_counts()` 只把“已保存且落在选中页”的项目素材计入汇总；项目 assets 物理存在不等于图库已保存。

## 路由与前端行为

- `/api/upload` 在写入原文件并完成提取后，创建 pending 项目，同时把提取到的 assets 立即合并进 `library["assets"]`，再原子写资料库；pending 不是临时内存态，而是正式资料库中的中间业务状态。
- 上传限制为 400 MB，服务会把整个 multipart 请求一次性读入内存；大文件有显著内存峰值风险。
- 上传异常处理仅返回 500；在已写原文件或已生成预览/素材后失败时，当前路由片段没有看到清理/回滚逻辑，存在孤儿文件风险。
- 前端上传成功文案使用 `project.total_asset_count || project.asset_count`；pending 项目两者固定为 0，因此即使 `data.assets` 已提取，也会显示“0 张图片”，属于明确的状态展示不一致风险。
- 前端允许在模板与图片两种模式间反复点击；页面文案也支持同时显示“模板 + 图片”。因此后端切到 template 时不清除 `assets_saved` 可能是刻意支持双用途，而不是可以直接认定的缺陷；需要规格/测试证据后再判断。
- storage-mode 路由会阻止该项目存在活动识别任务时切换，并在成功后写资料库；前端重新加载资料库再重开项目。

## 测试与治理

- 现有 Python/Node 测试中没有找到针对 `/api/upload`、`process_file`、`extract_pptx`、`extract_pdf`、`set_project_storage_mode` 或项目计数的直接回归；导入与项目数据缺少正常/边界/异常覆盖。
- 治理规则指定 10 的分支为 `task/10-import-data`、工作区为 `.worktrees/10-import-data`；修改代码还需要 00 明确指定本轮主任务，并确认没有其他任务主改 `server.py`/`web/app.js`。
- 工作区检查初期曾显示 detached HEAD，随后外部状态切换为治理规则指定的 `task/10-import-data`；该切换不是本线程执行。当前 HEAD 为 `f39f6e0fc212036584471a21aaf72cf92e69336c`。
- 功能任务不得访问主工作区正式 `workspace_data`；正式数据备份、迁移、恢复、清理和最终写入只能由 00 执行。
- 当前工作区没有本地 `workspace_data`，也没有链接目标；本轮未读取或修改正式数据。这符合隔离边界，但无法直接核验第二项目的当前真实字段。

## 分支同步状态

- `task/10-import-data` 相对 `main` 为 0 ahead / 1 behind；缺少 main 上的 `f9c460d docs: record overnight task setup`。
- 当前 20 任务相对共同基线只改动规划/治理/交接文件，没有改 `server.py` 或 `web/app.js`；暂未发现核心文件并发冲突证据。
- 10 不得自行合并 main；若 00 后续要求实施，应先由 00 确认是否把最新 main 同步到 10，再开始写代码。
