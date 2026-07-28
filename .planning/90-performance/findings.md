# 90 性能与后台优化发现

## 首轮只读结论

- 项目治理要求性能任务必须在独立 worktree 中进行，先测量、后修改，并提交修改前后指标。
- 90 任务没有正式数据写权限；正式数据迁移、发布、合并和回滚由 00 统一执行。
- 交接记录将 `server.py`、`web/app.js`、`web/app.css` 及现有测试列为核心上下文；本轮按 00 收束指令未继续读取这些代码。
- 现有根级 planning 文件属于 00 的全局记录，90 使用独立 `.planning/90-performance/`，避免覆盖全局上下文。

## Task 90 初步代码定位

- `web/app.js` 的 `loadLibrary()` 同时请求 `/api/library`、`/api/recognition/status` 和 `/api/composition`，多个保存/删除/识别按钮完成后再次调用它。
- `renderAssets()` 以过滤后的完整数组生成 HTML；`assetSearch` 每次输入直接触发完整重渲染，存在长列表重复构造 DOM 的候选瓶颈。
- `server.py` 的 `/api/library` 调用 `read_library()` 返回完整库；`read_library()` 已有内存缓存，但仍会深拷贝整个库并序列化完整 JSON 响应。
- 这些结论仅来自函数/路由索引，尚未作为性能瓶颈定论；必须通过隔离副本和重复基准测量确认。

## 实现细节确认

- `renderAssets()` 会对每个可见资产生成完整卡片 HTML，并为每张卡绑定多组事件；`updateBulkToolbar()` 又会重新过滤完整资产数组。
- `filteredAssets()` 为每个资产重新拼接风格、来源、分类、对象类型、页面类型和标签文本；搜索输入未做 debounce。
- `loadLibrary()` 三个请求并行，但 `/api/library` 返回完整库对象，之后还会触发筛选器、统计和当前视图渲染。
- 当前 worktree 没有 `workspace_data` 目录，适合使用临时隔离数据或纯函数基准，不应向正式数据路径写入。

## 修改前基线（I 盘副本，2026-07-28）

- 基线文件：I 盘恢复副本中的 `workspace_data/library.json`，787 assets、2 projects，源文件 2,267,975 bytes。
- `read_library()` 冷读 5 次中位数约 37.73 ms；命中内存缓存仍因 `copy.deepcopy` 需要约 21.31 ms。
- 对同一完整库调用 `json_bytes()` 20 次中位数约 9.47 ms；响应体约 1,430,732 bytes。
- 单次请求约 1.43 MB，且当前 `/api/library` 每次都会执行完整库读取/深拷贝与 JSON 序列化；这是真实服务调用路径上的可测量优化候选。

## 修改后基线

- 在相同 I 盘副本、相同 12 次请求脚本下，`/api/library` 中位数约 1.34 ms，响应体仍为 1,430,732 bytes。
- 首次请求仍执行正常读取和序列化，后续命中 mtime 响应缓存；未观察到响应内容变化。

## 回归结果

- bundled Python `-m unittest`: 78 tests passed.
- bundled Python `-m py_compile` on all root Python files: passed.
- bundled Node: `test_composition_export_ui.js`, `test_page_naming_ui.js`, `test_performance_optimizations.js`, `test_taxonomy_drag.js` all passed.
- System `node` PATH issue is environmental only; bundled runtime provided the valid regression evidence.

## 共享 worktree 变更审计

- 发现并保留未由本轮编写的 `web/app.js` `debounceAction(120ms)` 与 `test_performance_optimizations.js`；该改动属于同一性能范围，Node helper 测试已通过。
- 本轮后端改动仅涉及 `server.py` 的 `/api/library` 响应缓存与通用 JSON 字节发送 helper；未修改分类、导入、导出或正式数据。

## 已知风险

- 当前尚未取得任何后台、响应、加载、长列表或服务调用的基线指标，因此不能据此声称存在具体瓶颈或优化收益。
- 默认 Python 启动环境不可用，后续测量工具链可能需要切换到项目提供的运行时或其他可验证入口。
- 任何涉及服务启动、浏览器验证或缓存的操作都必须继续避开正式 `workspace_data`，并记录临时副本位置与清理方式。

## 待确认

- 00 尚未授权开始代码阅读后的测量或任何实现改动。
- 需要 00 指定下一轮允许使用的测量入口、测试副本和运行时后再继续。
