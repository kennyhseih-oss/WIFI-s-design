# Findings

- `deduplicate_library_assets()` 当前按 `(project_id, content_hash)` 合并资产并删除重复 PNG、重写 composition source。
- `remember_manual_asset_classification()` 仅记录分类记忆；`remembered_asset_result()` 只返回分类结果。
- manual-delete/manual-page-delete 目前不写 `asset_classification_memory`，且 `recognition_candidates()` 仅看资产自身 excluded。
- 测试通过 `setUp` 替换 `LIBRARY_FILE`/`ASSETS_DIR`，可安全使用临时副本。
- 删除记忆使用独立 `asset_exclusion_memory`，记录 `decision=exclude`、哈希和事件来源；仅 64 位十六进制哈希参与复用。
- `deduplicate_library_assets()` 现在保留全部资产与 PNG，仅在 exact hash 或显式 `near_duplicate_group` + 置信度 >= 0.98 时写入代表关系；低于阈值写 `near-duplicate-pending`。
- recognition candidates 与前端方案候选都隐藏有有效代表的 duplicate，但人工分类/草稿可绕过代表隐藏；来源引用数组不再重写。
- exact-content-hash 关系优先于 near-duplicate 标记，避免低置信相似元数据覆盖确定性同图判断。
- `migrate_library()` 必须先执行 legacy manual exclusion backfill，再 apply memory；事件键由 asset/project/source/source_pages 组成，兼容旧事件缺少 event_key 的记录。
- canonical 字段修复按资产计数，canonical 与 duplicate 同时首次建立关系时 changed 为 2；后续同样输入保持 0 变化。
- `apply_non_material_asset_policy()` 的幂等短路要求 content-rule、目标分类/子类/对象、置信度 >= 0.95、目标 reason、excluded、classified_at 和无 draft/review_state 同时成立；派生 `page_types` 可非空且保持不变。
