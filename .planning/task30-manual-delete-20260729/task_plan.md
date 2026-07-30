# Task 30 人工删除记忆与近似素材代表保留

## 范围
- 人工删除/manual-page-delete 写入可追溯偏好记忆，并按有效 content_hash 复用排除状态。
- exact hash 重复仅建立代表/duplicate_of 关系，保留原始 PNG、来源页、引用和人工分类优先级。
- 近似素材仅在确定性高置信条件下选代表；低置信保持待确认且不删除。

## 非范围
- 不读写正式 workspace_data，不改迁移目录/公共 API，不新增依赖，不启动服务。

## 阶段
- [completed] 阅读现有图库识别、删除、去重链路并补充 RED 测试
- [completed] 实现删除记忆、代表关系和 fail-closed 规则
- [completed] 运行定向/全量验证并记录证据

## 关键假设与验收
- 无效/空哈希不产生记忆、不触发去重或候选排除。
- 人工 manual/manual-review/manual-draft 优先于记忆与自动结果。
- 原图文件始终保留，代表关系可恢复、可追溯。
- 仅 exact hash 视为确定同图；近似关系由显式高置信标记驱动，否则待确认。

## 错误记录
- planning session-catchup.py 在当前 Python 环境失败：`source code string cannot contain null bytes`；改为直接读取规划文件。
- 预审 RED：迁移未回填既存 manual-delete 记忆；canonical-only exact/near 修复未计 changed；新增测试有乱码字面量。已分别补测试并修复。
- 预审 RED：content-rule 资产连续迁移会重写 `classified_at`；已增加目标状态短路并覆盖连续两次 policy/迁移。
- 预审复现：来源页派生 `page_types` 为非空时短路仍未命中；已移除空列表限制并保留派生页类型。
