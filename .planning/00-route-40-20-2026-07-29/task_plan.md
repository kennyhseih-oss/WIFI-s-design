# route-40-20-20260729-001 总控验收计划

## 目标

独立验收 Task 20 对页面分类控件中用户可见 `XXX/YYY` 内部简称的清理，受控提交并合并到 `main`，同时保证内部分类契约、保存行为与正式数据不变。

## 阶段

- [x] 接收 Task 20 与 Task 40 的完成回执
- [x] 独立核对差异边界并复跑目标验证
- [ ] 在 Task 20 分支受控提交并合并到 `main`
- [ ] 在 `main` 完成完整回归和正式数据哈希复核
- [ ] 同步任务基线并发送最终回执

## 安全边界

- 不修改 `workspace_data`、导出、日志、备份、缓存或临时文件。
- 不改变 `prefix_id/suffix`、`XXX-YYY` 内部格式、分类规则、后端/API 或自动保存状态。
- 只有 00 执行暂存、提交、合并与同步。
- 回滚使用合并提交的非破坏性 `git revert`；正式数据不参与本次发布。

## 错误记录

| 错误 | 尝试 | 处理 |
| --- | ---: | --- |
| 系统 Python 运行 `session-catchup.py` 时初始化失败，报 `source code string cannot contain null bytes` | 1 | 不重复该路径；改用 Codex 打包 Python |
