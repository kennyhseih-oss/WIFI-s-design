# Mur Design｜80 UI/UX 与设计系统

## 当前阶段

00 已完成保留历史的主线对齐；当前执行 Phase 1 Tasks 1-3。只允许外壳契约测试、`web/index.html`、`web/app.css` 和优化后的背景资源，不得修改 `web/app.js`。

## 目标

在不改变 Mur Design 业务规则的前提下，形成覆盖导入、原方案、页面分类、图片资料库、方案制作、预览导出及桌面/移动端的统一 UI/UX 设计方案。

## 范围

- `web/index.html`
- `web/app.js`
- `web/app.css`
- 与 UI 行为直接相关的现有测试/文档，只读核对
- Task 20 页面分类新状态的展示与交互契约，只做设计，不定义识别阈值或写入规则

## 明确边界

- 不修改 `workspace_data`、`library.json`、输出文件、缓存或正式数据。
- 不改变业务规则、页面分类记忆、识别结果和数据持久化语义。
- 不新增第三方依赖，不提交、不合并、不迁移分支。
- 本轮只修改 Task 80 scoped planning 与设计文档，不修改 `web/` 业务实现。
- 不修改页面识别规则、自动保存阈值、分类记忆、API、正式 `workspace_data`、依赖或 `main`。
- 与 Task 20 共享的页面分类交互先形成明确契约，实施时由 00/用户确认文件所有权后再动代码。

## 阶段状态

- [x] 阅读 `AGENTS.md`、`handoff.md`、根计划/发现/进度记录与治理文档。
- [x] 阅读现有 `web/index.html`、`web/app.js`、`web/app.css` 的结构与交互入口。
- [x] 获取官方 Web Interface Guidelines 文本并完成初步对照。
- [x] 建立本任务 scoped planning 记录。
- [x] 收到 00 指令，确认后续审查与实施范围。
- [x] RED：新增 UI 可访问性回归测试并确认失败。
- [x] GREEN：实现最小修复并通过新增测试。
- [x] 回归：Python/Node、浏览器与可访问性核对，完成边界审计。
- [x] 恢复最新治理、长期记忆和 Task 80 历史上下文。
- [x] 盘点全站页面、状态、控件、桌面/移动布局及现有 UI 测试。
- [x] 对照最新 Web Interface Guidelines 形成证据清单。
- [x] 比较设计方向并形成统一视觉/交互规范。
- [x] 输出页面分类新要求的 UI 状态与交互契约。
- [x] 明确分阶段实施范围、文件边界和 Task 20 冲突规避。
- [x] 完成设计文档自审并等待用户确认。
- [x] 00 代表用户批准方案 B、局部铜金纹理和移动端首屏调整。
- [x] 使用 `writing-plans` 编写阶段 1-4 详细 TDD 实施计划。
- [ ] 审计并提交设计文档、实施计划和 Task 80 scoped planning。
- [ ] 向 00 回报提交哈希并暂停，等待 main 对齐通知。
- [x] Phase 1 Task 1：外壳契约测试 RED。
- [x] Phase 1 Task 2：优化背景资源与单一 token 层 GREEN。
- [x] Phase 1 Task 3：桌面/移动外壳 GREEN。
- [x] Phase 1：Node、浏览器、可访问性与边界验证。
- [x] Phase 1：提交并在 Phase 2 Task 4 门禁暂停。

## 风险与错误

| 项目 | 影响 | 处理 |
| --- | --- | --- |
| planning session catch-up 脚本在当前 Python 环境启动时因 codec 源码含 null bytes 失败 | 无法使用脚本自动恢复旧会话上下文 | 已改为手动读取仓库交接与 planning 记录；未重复执行同一失败命令 |
| 仓库文档默认 PowerShell 编码显示为乱码 | 可能误读中文内容 | 使用 `Get-Content -Encoding utf8` 重新读取；未改动原文件 |
| 并行 `rg` 审查命令中的双引号被 PowerShell 误解析 | 首轮代码结构搜索未返回结果 | 改用单引号正则并拆分读取，不重复原命令 |
| 当前分支相对 main 落后 32、领先 1 | 直接实施或自行对齐可能破坏历史/产生冲突 | 只提交本轮设计记录；等待 00 以保留历史方式对齐，禁止 rebase/reset/merge |
| WebP 首次生成时 Python here-string 内的中文 I 盘路径被控制台转为 `?` | Pillow 无法打开源图，未生成目标文件 | 保留已验证哈希，改用 Unicode 环境变量传递绝对路径并强制检查子进程退出码；不重复内嵌路径方案 |
| 提交核验命令中 PowerShell 解析 `HEAD^{tree}` 失败 | 首次核验未打印树哈希 | 改用单引号包裹 Git revspec；不重复未转义写法 |

## 下一步

Phase 1 已完成并提交；当前停在 Phase 2 Task 4 门禁，等待 Task 20 API 契约和 00 的 `web/app.js` 独占授权。不得开始 Phase 2。
# 页面识别分组 UI（当前实施）

- [x] 核对并安全快进到 `main@4b18890`
- [x] 冻结分组读取、渲染与整组保存的前端契约
- [x] TDD：新增分组 UI RED 测试
- [x] 实现琥珀色汇总、分组编辑、整组保存与错误状态
- [x] 完成 Node/语法/桌面/390px/边界验证
- [x] 更新 scoped planning、提交并发送 `TASK_COMPLETE`
