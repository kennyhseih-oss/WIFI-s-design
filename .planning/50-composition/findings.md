# Findings: 50 方案制作与智能搭配

## 2026-07-28 初始检查

- 工作目录：`C:\Users\Administrator\.codex\worktrees\0269\软装设计软件`。
- `git status --short --branch` 显示 `## HEAD (no branch)`，与委派描述中的 `task/50-composition` 不一致。
- 工作树没有已修改或未跟踪业务文件。
- 项目根已有长期 `task_plan.md`、`findings.md`、`progress.md`、`handoff.md` 与 `AGENTS.md`。
- `.planning/50-composition/` 原先不存在，现作为本任务唯一写入区域建立。

## 待核验

- 指定文档中的任务边界、依赖关系与 00 协作协议。
- 范围内代码入口、数据流、现有测试和潜在交叉修改点。

## Git 边界核验

- `task/50-composition` 分支存在，指向 `f39f6e0fc212036584471a21aaf72cf92e69336c`。
- 当前 worktree 的分离 HEAD 也指向同一提交，因此代码基线与委派分支一致。
- `git worktree list --porcelain` 未显示 `task/50-composition` 被任何 worktree 绑定。
- 风险：继续产生提交会形成游离提交；但本轮明确禁止提交，且仅写计划记录，因此暂不切换分支。
- 最终收口验证时状态已变为 `## task/50-composition`；本轮没有执行 checkout、switch、branch、commit 或 merge，该变化来自外部状态。

## 工具环境

- 系统默认 Python：`C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe`，当前损坏。
- 可用备用 Python：`C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`。
- 会话恢复检查应使用备用运行时。

## 会话恢复

- 使用备用 Python 成功运行 `session-catchup.py`。
- 报告检测到 1 条未同步工具上下文，要求核对 `git diff --stat` 并重读根 `task_plan.md`、`progress.md`、`findings.md`。
- `AGENTS.md` 首次本地输出为终端编码乱码；已知规则以本轮用户注入内容为准，并将用 UTF-8 显式复核。

## 宪法与工作树复核

- 使用 UTF-8 完整读取 `AGENTS.md`，内容与用户注入的项目规则一致。
- 当前 `git diff --stat` 无业务差异；`git status --short` 仅显示新建的 `.planning/50-composition/`。
- 后续仍遵循：每两次查看即落盘、不新增依赖、不触碰禁改区、不提交或合并。

## 交接与治理结论

- `00 总控、架构与集成` 是唯一合并、正式数据迁移、发布入口。
- 50 的固定分支为 `task/50-composition`，治理登记工作区为 `.worktrees/50-composition`。
- 当前实际路径是 `C:\Users\Administrator\.codex\worktrees\0269\软装设计软件`，与治理登记的 `.worktrees/50-composition` 路径不一致；最终 Git 验证已正确绑定任务分支。
- 功能任务只能更新自己的 `.planning/<task-id>/`，根计划三文件属于 00，只读。
- 业务代码修改必须满足：独立分支/worktree 已就绪、planning 隔离、00 明确指定本轮主任务、没有其他任务同时主改核心文件。
- 核心冲突热点为 `server.py`、`web/app.js`、`web/app.css`，同一时间只能一个任务主改。
- 当前既有功能包括：模板选择、逐页制作、槽位替换、风格索引、锁定、重新搭配、确认后导出；无合格素材保留原图，按槽位比例匹配，方向相反自动翻转。
- 50 与 40 模板学习、60 预览导出的边界相邻；跨领域改动需指定唯一主任务。
- 正式 `workspace_data` 不得链接、访问或写入；测试应使用内存副本或本任务最小未跟踪测试副本。
- 当前最高产品方向“精确识别后自动保存”属于页面分类记忆领域，不在 50 范围内，且仍未实施。

## 已知产品限制（与 50 相关）

- 页面整体透视尚未完整保存地面锚点、地毯透视变换及页面级透视元数据。
- 地毯仍需客厅/卧室模板验证；复杂组合和方向不明显素材可能需要人工确认。
- 未知识别结果必须保留为“待确认/其他”，不能承诺绝对 100%。

## 根计划与进度中的既有实现

- 页面透视元数据已实现：模板提取写入 `layout.perspective`，旧模板运行时补齐，组合规范化、预览返回和导出计划均携带 `perspective`。
- 地面槽语义已收紧为一级类别明确为“地毯”；不能把组合家具槽误判为地面槽。
- 槽位分配已加入“适用页面 + 槽位语义”双重约束。
- 多成员组合资产不能绑定单个子槽，包括 `source_shape_key` 后备路径；语义明确槽位禁止一级类别回退。
- 无合格素材时保留模板原图；方向相反可自动翻转；替换图按槽位比例处理。
- 历史验证曾覆盖真实 PPT 模板提取、组合导出计划、客厅/主卧/次卧内存样张、Python 与 Node 回归。
- 同批历史工作还包含“第二个 PPT 自动分页”，但该能力属于 10/20 边界，50 后续不得顺手修改。
- 根记录中的测试数量是历史证据，不代表当前 worktree 的新鲜验证结果；本轮未运行测试，因为无业务改动且委派要求只建立上下文后暂停。

## 相关历史风险

- 组合家具/地毯槽曾因类别级回退和 `source_shape_key` 后备分支导致错误素材进入槽位。
- 旋转多成员组合槽曾出现失真替换；现有门禁依赖真实字段 `group_member_count > 1`。
- 页面透视目前主要是元数据与槽位几何，尚未覆盖完整地毯透视变换。

## 根 Findings 补充证据

- 组合状态入口为 `PUT /api/composition`，预览入口为 `POST /api/composition/preview`。
- 页面组合状态既有字段包括 `slide_number`、`sources`、`slot_assignments`、`locked_slots`、`variation`、`preview_url`。
- 透视契约挂在模板页 `layout.perspective`，包括 `version`、`canvas_aspect_ratio`、`ground_slots`、`ground_anchor`、`depth_order`。
- 透视元数据目前仅描述模板证据并随预览/导出计划传递，不改变现有替换几何。
- `composition_asset_is_allowed` 已负责适用页面过滤；`template_slot_accepts_asset` 是槽位语义门禁的既有复用点。
- 可靠的多成员组合判据是 `group_member_count > 1`，不能仅依赖可能为空的 `is_composite`。
- 根 `findings.md` 共 376 行；已通过分块和精确补读完成全文复核。

## 根 Findings 边界补充

- 受控页面命名、页面分类常驻控件、精确识别自动保存均属于 20/80 或 00 产品治理，不属于 50。
- `workspace_data` 曾存在启动迁移自动补齐素材 `page_types` 的历史风险，进一步证明 50 不应启动服务或读取/写入正式数据。
- 当前范围内只需依赖素材既有 `page_types` 作为搭配门禁输入，不拥有其生成、迁移或人工记忆规则。
- 分块读取 1-190、191-376，并精确补读 270-305 行，已消除截断缺口。

## 范围内代码入口

- 后端搭配链路：`server.py` 的 `asset_is_stored_for_composition`、`prune_composition_sources`、`template_slot_accepts_asset`、`composition_asset_is_allowed`、`suggest_composition_page`、`normalize_composition_pages`。
- 预览/计划边界：`composition_pages_with_perspective`、`render_composition_previews`、`build_composition_export_plan`；50 可读取其输入输出契约，但最终 PPT 交付实现归 60。
- 接口：`GET /api/composition`、`POST /api/composition/preview`、`PUT /api/composition`；`POST /api/composition/export` 属于 60 边界。
- 前端方案制作：`web/app.js` 约 1184-1419，覆盖模板选择、页面类型、槽位候选、替换、锁定、重新搭配、预览状态与持久化。
- 回归入口：`test_template_composition.py`、`test_composition_export_ui.js`。

## 历史 50 设计意图

- 用户侧最终生成耗时基线约 1.36 秒；历史长耗时主要来自反复学习、修复、渲染和核验，而非单次导出。
- 画布外弃用图片保留在图库，但不得成为模板展示槽位；部分越界但仍与页面相交的内容可保留。
- 自动搭配要产生变化，不能默认复刻模板原 `source_asset_id`，但变化不能破坏页面适用范围或槽位语义。
- 用户可逐页选择页面类型与模板页、单页重新搭配、点击槽位替换素材、按风格过滤候选、锁定/解锁槽位。
- 手动替换后默认锁定；重新搭配只能更换未锁定槽位。
- 候选默认“全部风格”，但必须适用于当前页面并匹配槽位类别/具体类型。
- 预览必须在 APP 内即时更新，用户确认后才允许交给 60 导出。
- 预览和下游图片准备应共享透明 alpha 主体边界裁剪与比例匹配原则，避免抠图主体过小。

## 后端搭配核心（`server.py:559-1042`）

- `asset_is_stored_for_composition` 要求素材所属项目已保存素材，并且素材来源页与项目选择保存的素材页相交。
- `prune_composition_sources` 会移除不存在、已排除、效果图、未保存或页面类型不适用的 source。
- 图片适配支持透明边界裁剪、主体方向信号、自动水平翻转；背景用 cover，普通透明素材用 contain，另有 fit-width。
- `derive_template_perspective_metadata` 只从明确一级类别“地毯”推导地面槽与锚点，并按 PPT 层级生成 `depth_order`。
- `template_slot_accepts_asset` 必须先严格匹配一级类别；槽位有明确具体类型时严格匹配具体类型，否则有明确子类时严格匹配子类。
- `template_slot_match_score` 综合模板源身份、具体类型、子类、一级类别与主体宽高比；背景/非背景错配有强惩罚。
- `composition_asset_is_allowed` 同时执行素材状态、排除/效果图、已保存项目与当前页面适用范围门禁。
- `suggest_composition_page` 优先使用非模板原素材；仅在最高分 10 分以内候选中按 `variation + slot_index` 轮换。
- `locked_slots` 对应已有 assignment 会直接保留；未锁定槽位才参与重新搭配。
- `assign_assets_to_template_slots` 是导出计划装配辅助，与面向用户的 `suggest_composition_page` 语义不同；后续修改必须区分这两条链路。

## 组合规范化、预览与前端编辑器

- `normalize_composition_pages` 限制最多 200 页，校验模板与模板页，归一化 `variation`、锁定槽和 assignment，并按当前页面适用范围过滤素材 ID。
- 旧 composition 的透视元数据通过 `composition_pages_with_perspective` 只读补齐，不写回正式数据。
- 预览与导出计划共享 `build_composition_export_plan` 和槽位 assignment；预览缓存摘要包含模板、页面、模板页、assignment 与 perspective。
- 前端替换操作会写入 `slot_assignments`、补充 `sources`、自动锁定该槽位并立即请求新预览。
- 页面类型或模板页变化会清空 sources、assignment、锁定与预览；单页重搭配仅递增 `variation`。
- `compositionPreviewRequestId` 会丢弃过期预览响应，避免较慢请求覆盖最新页面状态。
- 预览成功后会静默持久化 composition；任何预览请求都会把客户端确认状态重置为 false。

## 待 00 指令后验证的风险

- 前端 `compositionSlotCandidates` 在严格类别/具体类型/子类候选为空时，会退化为同一级类别候选；后端 `suggest_composition_page` 已取消该退化。手动替换列表与智能搭配语义可能不一致。
- 后端 normalize 对 assignment 的最终过滤只校验页面适用范围，不逐槽再次调用 `template_slot_accepts_asset`；导出计划的 override 装配会做槽位校验，因此错误候选可能在 UI 选择、预览/导出装配间表现不一致。
- 全局搜索确认：`state.compositionConfirmed` 只有 `exportCompositionPpt()` 通过前置门禁后才会设为 true，但该函数入口和按钮启用又要求它预先为 true；当前前端“确认并导出”状态机静态上不可达。
- `web/index.html` 只有一个初始 disabled 的“确认并导出 PPT”按钮，没有独立确认按钮；现有 Node 测试只测 `compositionCanExport` 纯函数，未覆盖状态转换。
- 后端已把预览画布恢复为模板宽高比，但 `.composition-preview-image` 仍固定 `aspect-ratio: 16 / 9`，内部图片为 `object-fit: cover`；1.414:1 模板在网页上可能再次被裁切，需浏览器几何/截图验证。
- 以上仅是静态风险记录，本轮未修改代码，也未启动会写预览缓存或正式数据的服务验证。

## 现有测试覆盖

- `test_template_composition.py` 覆盖模板页选择、透视元数据、组坐标、背景槽、画布外图片排除、槽位分类记录与未分配原图保留。
- 组合/素材覆盖包括：多成员组合不绑定子槽、比例评分、透明裁边、方向翻转、fit-width、模板比例恢复、未知槽不抢占明确素材、重复原素材复用、错误类别不强塞、手动 override 优先。
- 智能建议覆盖：优先非模板素材、页面适用范围隔离、禁止同一级类别错误具体类型回退。
- 服务端确认测试只验证 payload 中 `confirmed` 必须为 true。
- `test_composition_export_ui.js` 只提取并测试 `compositionCanExport` 三种纯函数输入，不执行真实状态转换或点击流程。

## 测试缺口

- 没有覆盖 `compositionConfirmed` 从 false 到 true 的前端交互，因此未阻止当前不可达确认状态。
- 没有覆盖 `compositionSlotCandidates` 严格候选为空后的一级类别退化，与后端槽位语义不一致。
- 没有浏览器/CSS 测试验证非 16:9 模板预览不会被容器 `object-fit: cover` 裁切。
- 锁定槽重新搭配、过期预览响应丢弃、preview 后静默持久化只在实现中可见，当前相关测试未直接断言。
- PowerPoint 三页真实导出测试受本机 PowerPoint 可用性条件控制，可能被跳过；属于 60 的交付验证边界。

## 接口与持久化边界

- `GET /api/composition` 返回模板 ID 与只读补齐 perspective 的 composition pages。
- `POST /api/composition/preview` 从 library 副本规范化组合，但 `render_composition_previews` 会向预览目录生成图片；不能在本轮对正式路径执行。
- `PUT /api/composition` 会再次 auto-suggest/normalize 后直接 `write_library`，属于明确禁止的正式数据写入。
- `POST /api/composition/export` 会在导出目录生成最终 PPT，明确属于 60 且本轮禁止执行。
- 服务端确认门禁只校验请求体 `{confirmed: true}`，没有预览版本、composition 摘要或一次性确认令牌；即使前端状态机修复，也无法从服务端证明导出内容等于用户刚确认的预览。
- 前端启动时并行加载 library、识别状态和 composition，并重建按页面类型分组的轻量素材索引；替换筛选不重复拉取整个 library。
- 进入方案制作视图时，如果已有模板页但缺少 preview URL，会自动触发预览生成；在正式数据 worktree 中打开该视图可能产生预览文件，验收需使用隔离测试数据。

## 首轮只读核查结论

### 状态

- 指定治理、交接、根计划三文件及范围内实现已完成首轮阅读。
- 既有智能搭配主体已具备：页面适用范围过滤、槽位语义匹配、非模板素材轮换、比例评分、锁定/解锁、单页重搭配、槽位替换、预览与透视元数据传递。
- 本轮没有形成业务实现，也没有新鲜功能测试结果；历史通过记录只作为上下文。

### 任务边界

- 50 拥有方案制作、素材组合、槽位匹配和智能搭配规则。
- 40 拥有模板学习与版式结构；50 只消费模板槽位契约，涉及模板学习应由 00 指定主任务。
- 60 拥有最终 PPT 导出与交付；50 可维护导出前的组合/预览契约，不修改最终导出实现。
- 10/20 拥有导入、页面分类与长期分类记忆；50 只读取既有页面类型和素材适用范围。
- 正式数据、备份、迁移、发布、合并均只属于 00。

### 主要风险

- 当前 worktree 最终已绑定 `task/50-composition`；剩余治理偏差仅为实际路径不等于登记的 `.worktrees/50-composition`，是否接受 Codex 托管路径由 00 决定。
- 前端手动替换候选存在一级类别退化，可能与后端严格槽位语义不一致。
- 前端确认状态静态上不可达：没有在导出门禁前把 `compositionConfirmed` 设为 true 的入口。
- 服务端确认只信任布尔值，未绑定用户实际确认的预览版本或内容摘要。
- 后端预览已恢复模板比例，但前端预览容器仍固定 16:9 + cover，非 16:9 模板可能被裁切。
- 上述风险缺少对应的状态机、候选一致性和浏览器比例回归测试。

### Planning 路径

- `.planning/50-composition/task_plan.md`
- `.planning/50-composition/findings.md`
- `.planning/50-composition/progress.md`

### 下一步

- 暂停等待 00。
- 后续只能处理 00 明确指派且完成核心文件主改权确认的事项。
- 推荐优先顺序：确认/导出状态机可达性 -> 前后端槽位候选一致性 -> 模板比例预览显示；最终导出令牌/摘要契约需与 60 协同。

## 2026-07-28 实现决策

- 00 已批准按现有 planning 实施三项前端修复；不扩展到服务端导出令牌/摘要契约。
- 严格候选：删除 `compositionSlotCandidates` 的一级类别 fallback，严格匹配为空即显示空候选。
- 受控确认：增加显式“确认当前预览”动作；只有模板、页面、素材/assignment、preview URL 全部就绪且无 busy/error 时可确认。
- 确认失效：模板、页面类型、模板页、槽位替换、锁定、重新搭配、新增/删除页面或重新加载均保持/恢复 false；确认本身不写正式数据。
- 动态比例：用 `perspective.canvas_aspect_ratio` 驱动预览容器，非法值回退 16:9；图片使用 contain，避免 1.414:1 被 cover 裁切。
- TDD 文件：扩展现有 `test_composition_export_ui.js`，不新增依赖。

## TDD 目标契约

- 严格候选 RED：家具/茶几槽只有家具/床素材时，`compositionSlotCandidates` 必须返回空数组；当前实现错误返回床。
- 确认路径 RED：预览完整且无 busy/error 时，显式确认函数必须把确认状态置为 true；预览缺失时必须拒绝。
- 比例 RED：`canvas_aspect_ratio=1.414105` 必须生成动态预览比例标记，且 CSS 不得再固定 16/9 + cover。
- Node 测试只加载实际生产帮助函数并使用内存数据，不访问网络、文件库或 `workspace_data`。

## 最终实现范围

- `web/app.js`：删除候选一级类别 fallback；新增预览就绪判断、显式确认、删除后确认失效、动态预览比例。
- `web/app.css`：确认条允许紧凑换行；预览容器使用动态比例，图片改为 contain。
- `test_composition_export_ui.js`：覆盖严格候选、确认接受/拒绝/可达性、删除失效、1.414105 比例与 CSS 不裁切契约。
- 后端、最终导出路由、导入、分页命名、人工分类优先规则与依赖均未修改。

## Diff 与边界审计

- 当前分支：`task/50-composition`。
- 已跟踪变更白名单仅 `test_composition_export_ui.js`、`web/app.css`、`web/app.js`。
- 禁改文件/路径审计为空：`server.py`、`vision_worker.py`、`web/index.html`、导入/识别/分页命名测试、依赖锁文件、`workspace_data`、docs 均无 Git 差异。
- `git diff --check` 无输出。
- 本 worktree 当前存在被忽略的 `workspace_data` 路径；尚未写入或读取其业务内容，下一步只读核对是否为空测试目录。
- 只读核对结果：本 worktree `workspace_data` 为 0 文件、0 字节、无 `library.json`，仅含 assets/composition_thumbs/exports/originals/previews 5 个空目录；属于测试导入产生的本地空壳，不是 G 盘正式数据。
- 已验证目标绝对路径位于当前 worktree 且文件数仍为 0，随后删除空壳；最终 `Test-Path` 为 false。未访问或修改 G 盘正式数据。

## UI 状态与响应式结果

- 未就绪：无模板、无页面、无素材/assignment、缺 preview URL、预览 busy 或 error 时，“确认当前预览”保持 disabled。
- 已就绪未确认：确认按钮可达；点击后 `compositionConfirmed=true`，状态条显示可导出，页头导出按钮启用。
- 已确认：确认按钮显示“预览已确认”并 disabled；删除页面或任何触发新预览的变更会清除确认。
- 桌面：确认信息、页数与紧凑确认按钮同一状态条排列；动态 aspect-ratio 与返回预览一致。
- 窄屏/移动：状态条允许 flex-wrap，确认动作保持右侧动作组并可换行；既有 650px 方案编辑器单列规则保持不变。
- 图片使用 contain；即使返回图片比例有细小偏差，也不会被 cover 裁切。槽位覆盖层继续相对同一动态比例容器定位。

## 残余边界

- 本轮没有启动浏览器或本地服务，避免 composition 视图自动生成预览文件或触发正式数据路径；视觉风险由动态比例/CSS 契约和现有响应式规则约束。
- 最终 PPT 导出服务端仍只校验 `{confirmed: true}`，没有绑定预览摘要；该问题属于 60/00，Task 50 未越界修改。

## 外部 Git 状态变化

- 首次最终 diff 审计时 HEAD 仍为 `f39f6e0`，业务 diff 是 3 个白名单文件。
- 随后 HEAD 被外部推进为 `0bb0f7b feat: enforce composition slot confirmation`；该提交已经包含 Task 50 的业务实现、CSS 和 Node 测试。
- 本任务未执行 `git add`、`git commit`、merge、push 或 rebase，也不会回退共享工作树中的外部提交。
- 当前本地 diff 因此只剩提交后继续更新的 `.planning/50-composition/` 三文件；00 需要确认该提交来源与保留策略。
- 提交完整 ID 为 `0bb0f7bf9aec618842221ca3c328dd63e5ef3619`，作者/提交者均为 `Mur Design 00 <mur-design-00@local>`，时间 2026-07-28 08:56:31 +08:00。
- 提交文件严格为三份 Task 50 planning、`test_composition_export_ui.js`、`web/app.css`、`web/app.js`；没有禁改路径。
- 当前工作文件用 UTF-8 读取，中文文案正常；`git show | rg` 中的问号只是 PowerShell 原生管道编码显示问题，不是文件损坏。
- 并行外部验证再次创建了本 worktree 的空 `workspace_data`：0 文件、无 `library.json`、同样 5 个空目录；需再次安全清理。
- 已再次确认绝对路径位于当前 worktree、0 文件、无 `library.json` 后清理；清理后 `Test-Path=false`。
