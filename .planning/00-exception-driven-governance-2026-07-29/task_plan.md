# 子任务自主交付与 00 异常介入试运行

## Amendment v2 (2026-07-29)

- [x] Remove user-facing workflow-mode choice.
- [x] Define direct single-task delivery and one-hop wrong-task routing.
- [x] Define multi-domain misroute escalation to 00 without source-task participation.
- [x] Keep same-domain multi-step commands within the target task.
- [x] Preserve conflict, formal-data, protected-path, failure and rollback gates.

## 目标

将日常单任务流程改为“子任务自主交付、00 异常介入”，减少重复转交、重复验收、全量回归和无意义的全工作区同步，同时保留正式数据、跨任务、公共接口和冲突场景的安全门禁。

## 阶段

- [x] 用户确认试运行方向
- [x] 写入设计与实施计划
- [x] 更新治理规则和用户操作手册
- [x] 验证规则无矛盾并提交 `main`
- [x] 同步 10–90 并发送试运行协议

## 边界

- 只修改治理、手册、设计、计划和 scoped planning。
- 不修改业务代码、依赖或正式 `workspace_data`。
- 规则标记为可调整的试运行版本；实际使用后可按用户反馈修订。

## 回滚

- 文档规则使用独立提交；不适用时通过 `git revert` 回退。
- 子任务已有业务分支与正式数据不受本次规则变更影响。

## 错误记录

| 错误 | 尝试 | 处理 |
| --- | ---: | --- |
| 暂无 | 0 | - |
| 规则扫描把新文档中的说明性旧词误判为旧集中验收要求 | 1 | 改写说明为“二次总控确认消息”，不改变协议含义后重跑扫描 |
| 最终审计补丁使用了与当前 scoped task_plan 不一致的旧行文案 | 1 | 文件未改变；读取当前内容后使用精确上下文重新应用 |
