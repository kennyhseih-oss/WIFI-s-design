# 50 方案制作与智能搭配

## 目标

在不触碰正式数据、导入、分页命名、最终 PPT 导出和依赖的前提下，修复方案制作中的严格槽位候选、受控确认路径和非 16:9 预览显示。

## 范围与边界

- 范围：方案制作、素材组合、槽位匹配、智能搭配规则。
- 禁止修改：正式 `workspace_data`、导入、页面分类记忆、最终 PPT 导出。
- 禁止新增依赖。
- 禁止提交或合并。
- 00 已于 2026-07-28 授权在 Task 50 范围内修改实现与测试。

## 阶段

| 阶段 | 状态 | 说明 |
|---|---|---|
| 1. 核对会话、分支与工作树边界 | 完成 | 初始为分离 HEAD；最终验证已绑定 task/50-composition，只有 scoped planning 未跟踪 |
| 2. 阅读指定治理与交接资料 | 完成 | 已完整读取 AGENTS、handoff、根计划三文件与治理文档 |
| 3. 定位并阅读范围内代码 | 完成 | 已读后端搭配链路、前端编辑器、接口、样式与测试 |
| 4. 固化状态、边界、风险与下一步 | 完成 | 已按 00 指令收口，暂停等待后续指令 |
| 5. 恢复实现上下文与基线 | 完成 | 分支正确，无已跟踪差异；scoped planning 已完整恢复 |
| 6. TDD：严格槽位候选 | 完成 | RED 返回错误床素材；GREEN 删除一级类别 fallback，目标 Node 通过 |
| 7. TDD：受控确认路径 | 完成 | RED 缺 readiness/删除失效；GREEN 显式确认、拒绝缺预览并删除后失效 |
| 8. TDD：模板比例预览 | 完成 | RED 缺比例 helper；GREEN 动态比例 + contain，目标 Node 通过 |
| 9. 完整验证与边界审计 | 完成 | Python 78/78、3 Node、编译、diff、白名单与禁区审计通过 |
| 10. 向 00 交接 | 完成 | planning 已更新，准备短报告；未提交未合并 |

## 决策

- 不因委派描述与实际 Git 状态不一致而自行切换、创建分支。
- 业务修改仅限 Task 50 所需的 `web/app.js`、`web/app.css` 与相关测试；如后端无需改动则保持不变。
- 初始“分支存在但 worktree 未绑定”事实已记录；最终验证显示已外部绑定，本轮未执行任何 Git 状态变更。
- 根 `task_plan.md`、`findings.md`、`progress.md` 属于 00，只读不改；50 仅更新本 scoped planning。
- 00 当前指令已解除只读暂停，但不授权导入、分页命名、正式数据、最终 PPT 导出、依赖、提交或合并。
- 采用三段独立 RED -> GREEN；每项先看预期失败，再写最小生产代码。
- 三项修复均限制在 `web/app.js`、`web/app.css`、`test_composition_export_ui.js`；不修改后端与最终导出路由。
- 确认路径采用方案页内显式“确认当前预览”动作，只有预览完整、无进行中请求或错误时可确认；任一组合变化立即失效。
- 预览比例从 `page.perspective.canvas_aspect_ratio` 派生，未知/无效比例才回退 16:9；图片使用不裁切显示。

## 当前状态

- 首轮只读核查已收口，Task 50 实现已启动。
- 最终 `git status --short --branch` 显示 `task/50-composition`。
- 当前尚无已跟踪业务差异，只有 `.planning/50-composition/` 未跟踪。
- 未提交、未合并、未切换分支。
- 收口期间 HEAD 被外部推进到 `0bb0f7b feat: enforce composition slot confirmation`；本任务未执行提交操作。

## 下一步

- 先补充三项失败回归并分别确认 RED。
- 再实现严格候选、显式确认和动态预览比例。
- 最后执行完整自动化、编译、diff 与边界审计；不启动会写正式数据的服务流程。
- 00 已确认外部提交 `0bb0f7b` 为本任务实现，已纳入 main；本任务不回退共享状态。

## 实现结果

- 严格槽位候选为空时不再退化到一级类别，保留“不确定/无合格素材不替换”的安全行为。
- 方案制作页新增显式“确认当前预览”；完整预览才可确认，删除/替换/重搭配等变化会保持或恢复未确认。
- 页面 perspective 比例驱动预览容器；1.414:1 不再塞入固定 16:9 cover 容器。
- 未修改后端、最终 PPT 导出、导入、分页命名、正式数据或依赖。

## 验证结果

- 目标 Python：30/30。
- 完整 Python：78/78。
- Node：组合导出 UI、页面命名 UI、分类拖拽全部通过。
- `node --check web/app.js` 通过。
- `py_compile server.py vision_worker.py` 通过。
- `git diff --check`、变更白名单与禁改路径审计通过。
- 测试生成的本地空 `workspace_data` 与根 `__pycache__` 已安全清理。
- 外部并行验证二次创建的空 `workspace_data` 也已在路径/0 文件/无 `library.json` 校验后清理。

## 交接边界

- 浏览器/服务验收未启动，因为当前 composition 视图可能生成预览文件，且 00 明确禁止触碰正式数据路径；本轮用纯函数 Node 与 CSS 契约覆盖桌面/移动状态。
- 服务端确认仍是最终导出领域的布尔门禁，未改为预览摘要/令牌；按 00 边界留给 60/00 决策。
- 不提交、不合并；等待 00 检查 diff 与集成。
- 外部提交 `0bb0f7b` 已包含本轮三项业务改动与测试；本任务没有执行 add/commit/merge/push。

## 错误记录

| 错误 | 尝试 | 处理 |
|---|---|---|
| 默认 Python 3.12 启动失败：`init_fs_encoding` / `source code string cannot contain null bytes` | 运行 planning-with-files 的 session-catchup.py | 已记录；后续查找可用工作区 Python 运行时后再尝试，不重复使用损坏运行时 |
| PowerShell 默认编码读取 `AGENTS.md` 出现中文乱码 | 首次本地读取 | 后续使用 `Get-Content -Encoding utf8`；本轮已注入的 AGENTS 内容仍作为有效规则 |
| 根 `findings.md` 整文件输出被工具截断 | 1 | 已用标题索引定位结构；改为两个明确行区间完整重读 |
| scoped planning 更新补丁上下文放错文件 | 1 | 补丁校验失败、文件未变；读取当前文件后拆为精确小补丁 |
| 确认 GREEN 首跑测试沙箱缺少 readiness helper | 1 | 生产逻辑未变；测试先加载 `compositionPreviewIsReady` 再加载 `compositionCanExport` |
| vm 测试桩的 `this` 未指向 sandbox | 1 | 行为断言已到确认状态；改用闭包计数 render 调用，不改生产代码 |
| 最终白名单核验时 HEAD 被外部推进 | 1 | 定位到外部提交 `0bb0f7b` 已包含 Task 50 改动；不回退外部状态，改按提交 + 当前 planning diff 审计 |
| 外部状态记录补丁上下文不匹配 | 1 | 补丁被拒绝、文件未变；读取当前 scoped 文件后用精确上下文更新 |
