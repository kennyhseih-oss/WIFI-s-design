# 新方案导入与页面识别计划

## Final verification (2026-07-29)

- [x] Browser read-only smoke check completed on A332 project.
- [x] The "原方案页面" section contains exactly one visible and enabled "识别页面类型" button.
- [x] The button was not clicked; no formal workspace data was written by this check.
- [x] Test tab was finalized and closed.

### Verification note

- Python verification attempt 1 failed before test collection with an interpreter startup error: `init_fs_encoding` and `source code string cannot contain null bytes`. Treat as environment diagnostics, not a product test result; retry via an independent launcher before final claims.
- The independent bundled Python launcher passed the direct unittest entry (`32 tests, OK`) and `py_compile`; bundled Node passed the UI helper test and `--check`.

## 目标

识别用户新导入的方案页面，保留用户随后查看、修改和人工分类的入口；跨任务由 00 统一协调，正式数据写入由 00 控制。

## 阶段

- [x] 确认新方案是否已导入及项目状态
- [x] Task 10 完成导入/项目数据确认
- [x] Task 20 完成页面识别准备
- [x] 00 控制正式识别写入
- [x] 验证数据完整性并交付用户检查

## 边界

- Task 10 负责导入、项目和页面原始数据完整性。
- Task 20 负责页面类型、细节类型、分页名称和分类记忆。
- 00 负责正式 `workspace_data` 写入、备份、回滚和最终状态确认。
- 用户后续修改优先级最高，识别不得覆盖人工修改。
- 不触碰图片素材分类、模板搭配或最终 PPT 导出。

## 错误记录

| 错误 | 尝试 | 处理 |
| --- | ---: | --- |
| 暂无 | 0 | - |
| 只读项目详情脚本因 PowerShell 换行拼接错误退出 | 1 | 未触碰数据；改用分步变量和明确语句分隔重新读取 |
| Task 20 差异检查命令手写了错误提交哈希 | 1 | 未读取或修改代码；改用已确认的短提交号 `651d1b3` |
| 重启前正式 `library.json` 哈希从历史基线 `93B2…` 变为 `9DBE…` | 1 | 未停止服务或写入；先结构化比对用户导入变化，再决定重启 |
| 结构化比对脚本把 I 盘中文路径传给 Python 时编码失败 | 1 | 未读写数据；改用 PowerShell `ConvertFrom-Json` 直接比对 |
| 重启前哈希差异调查完成 | 1 | 差异来自用户对 A332 的储存操作：`pending`→`assets`、保存 511 张图片；项目/素材总数不变，页面分类 0 处变化 |
| 第一次服务重启未在等待窗口内恢复 | 1 | 未重复启动；先读取端口、进程和 `server.log`/`server-error.log`，再选择恢复方式 |
| 静态服务冒烟首次用中文响应匹配误判按钮缺失 | 1 | 进程工作目录确认是主工作区，ASCII `recognizePageNames` 已命中；改用浏览器 DOM 只读检查 |
