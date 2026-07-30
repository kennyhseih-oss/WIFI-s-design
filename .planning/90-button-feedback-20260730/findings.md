# Task 90 性能发现

## 最终实现与验证

- 生产改动严格限制在 `prune_composition_sources()`：从传入 library snapshot 构建一次 page catalog，并复用于所有素材规范化调用。
- 当前格式的 787 素材隔离副本上，新旧路径的 composition 输出完全一致，未改变裁剪结果。
- 性能从原中位数 928.8 ms 降至最终 15 次中位数 1.381 ms、P95 1.773 ms、最大 2.141 ms。
- RED 测试在移除优化时稳定因 `unexpected library reread` 失败；恢复两行优化后 GREEN。
- Python 159 项、Node 6 个脚本、Python 语法编译与 diff 格式检查均通过。
- 未修改 `web/app.js`、`web/app.css`、公共 API、分类/导入/导出规则、依赖或正式 `workspace_data`。

## 基线准备

- 00 已正式授权 Task 90 开始按钮反馈和全链路性能测量。
- 当前分支 `task/90-performance` 为 `fa5f0a0`，main 为 `6ddfb6e`；先只读核对差异，不自行同步 main。
- 本轮使用隔离数据和项目 bundled runtime，禁止写入正式 `workspace_data`。
- 历史 Task 90 已优化 `/api/library` 响应缓存与图库搜索 debounce；本轮需从当前 main 重新测量，不能直接沿用旧指标。

## 阻塞发现

- Task 90 与 main 的 merge-base 仍是 `fa5f0a0`；main 已前进到 `687e44b`。
- 差异包含 `server.py` 约 554 行新增/调整、`web/app.js` 约 51 行、`web/app.css` 约 6 行，以及识别、图库和页面命名测试。
- 这些文件正是本次性能测量的核心路径，旧分支测量不能代表当前 main；自行同步又触发“main 前进/核心文件冲突交 00”规则。
- 因此尚未采集按钮/API 数值，避免生成失真的基线。

## 待测量

- 按钮到真实状态反馈：目标小于 100 ms。
- 浏览器主线程长任务：目标不超过 50 ms。
- API：TTFB、总耗时、响应大小、重复请求与重复读写。
- 后台：启动迁移、库读写、只读计算缓存和并发重复提交。

## 最新代码索引

- 已有即时真实状态：储存方式、模板识别、页面类型识别、分类选项、单图分类、识别启动、导出、上传等路径在 `fetch()` 前调用 `setStatus()`；其中部分同时禁用按钮。
- 缺少显式请求前反馈的候选：删除/恢复方案页、保存页面分类、保存单页素材、保存待确认分类、批量删除、重置识别等路径，需要浏览器实测点击后首个 DOM 状态变化。
- `loadLibrary()` 每次并行请求 `/api/library`、`/api/recognition/status`、`/api/composition`；多种写操作完成后再调用它，存在写响应后重复全量读取候选。
- `renderAssets()` 和 `renderPendingReviewPanel()` 都会处理完整过滤结果并重新生成卡片/绑定事件；需要用 787 项及更大隔离数据测试 50 ms 长任务门槛。
- 后端当前已有 `/api/library` 序列化响应缓存；本轮重点转向其他只读接口和写后重复读取。

## 精读确认

- `requestCompositionPreview()` 在请求前设置 `compositionPreviewBusy` 并立即渲染，反馈路径合理；成功后固定再调用 `persistComposition(true)`，一次预览会产生一次预览请求加一次全库写请求。
- `chooseStorageMode()`、删除/恢复页面、批量删除没有禁用触发按钮；网络返回前可以再次触发，存在重复提交风险。
- `savePendingClassifications()` 仅尝试禁用 `#saveAllClassifications`，单卡保存按钮没有直接忙碌反馈；请求完成后又执行 `loadLibrary(false)` 和 `renderAssets()`。
- `deleteSelectedAssets()` 请求前没有状态文本或按钮禁用；成功后完整 `loadLibrary(false)` 再完整 `renderAssets()`。
- `updateAsset()` 有请求前状态，但服务返回单个已更新资产后仍可能调用完整 `renderAssets()`；后台每次 PATCH 都深拷贝并重写完整 `library.json`。
- 服务启动固定执行恢复检查、`migrate_library()` 和效果图恢复；需要在隔离副本中测量重复启动成本和无变化迁移成本。

## 00 同步结果

- Task 90 和 main 均为 `be02547`，只快进完成，无冲突。
- 工作区仅保留本轮未跟踪 scoped planning；无业务文件改动。
- 系统没有 `npx`，但 bundled Node runtime 已包含 `playwright`；测量工具不得写入项目依赖清单。
- Bundled Chromium 可执行文件已确认可用，无需下载浏览器或安装依赖。

## 隔离数据集

- 使用 I 盘 2026-07-28 恢复副本，`library.json` 2,267,975 bytes、787 assets、2 projects、119 slides、3 composition pages。
- 数据副本含 40 个已排除资产、一个已保存模板项目；没有 pending review，因此保存待确认分类场景将在临时副本中最小化构造。
- 该副本不属于运行中的正式 `workspace_data`，测量前会再复制到单独 Task 90 临时目录。
- 两个原始 PPTX 副本约 99.2 MB 和 179.9 MB；完整复制真实模板/资产会扩大临时数据，预览/导出采用最小合成 PPTX 验证成功路径，787 项副本用于库规模与写操作基线。

## API 场景准备

- 页面类型识别和保存分类均为本地确定性写操作，可直接在 787 项临时副本上测量。
- 模板识别要求原始 PPTX；预览/导出要求已学习模板与组合页，因此将通过最小合成 PPTX 完成真实成功路径，不使用错误响应替代。
- 写操作每个场景前恢复独立临时副本，避免场景互相污染。

## API 基线（787 assets，隔离副本）

- `/api/library` 冷请求：TTFB 57.2 ms，总 58.2 ms；热请求中位数 TTFB 1.29 ms，总 2.90 ms。
- `/api/composition` GET 中位数：TTFB 34.5 ms，总 35.4 ms。
- `/api/recognition/status` 中位数：TTFB / 总耗时均约 2,007.1 ms。
- 页面类型识别（67 页）：TTFB 146.2 ms，总 147.0 ms，响应约 530 KB。
- 储存模式（52 页）：TTFB 148.2 ms，总 149.4 ms，响应约 331 KB。
- 保存 10 个待确认分类：TTFB 1,351.4 ms，总 1,352.8 ms。
- 批量删除 50 张：TTFB 1,278.7 ms，总 1,279.2 ms。
- 单图 PATCH（无业务变化标签）：TTFB 1,318.9 ms，总 1,319.6 ms。
- 方案制作 PUT（3 页）：TTFB 250.7 ms，总 251.4 ms。

## 最小合成 PPT 成功路径基线

- 1 页、1 图合成 PPTX 导入：TTFB / 总耗时约 12,350 ms；按钮必须立即反馈且防重复提交。
- 储存模式：约 8.1 ms；模板识别：约 12.9 ms；方案制作 PUT：约 7.6 ms。
- 预览生成：约 105.5 ms；预览后追加保存：约 14.2 ms。
- 导出首次因资产“待确认”按规则返回 400；修正临时资产后仍提示原始模板不存在，尽管 source URL 与临时 originals 文件名一致。导出成功路径继续诊断，不把 400 当成性能数据。
- 将测试进程中函数默认目录显式指向隔离 root 后，导出成功：TTFB 147.0 ms，总 147.1 ms，生成 1 页、替换 1 图、28,734 bytes PPTX。

## 瓶颈排序

1. `/api/recognition/status` 同步健康检查：稳定约 2,007 ms；拖住所有 `loadLibrary()`，影响初始加载和写后刷新。建议 Task 80/00 协调前端把 library 渲染与 recognition 状态解耦；后端异步/缓存需单独评估状态新鲜度，当前不改公共行为。
2. `prune_composition_sources()` 重复读取整库：中位数 928.8 ms；直接造成保存分类、批量删除、单图 PATCH 的 1.28-1.35 秒后台耗时。可由 Task 90 独立修复。
3. 图库全量 DOM 重建：225 卡片每次 55-59 ms，切入视图产生 57/87 ms Long Task；需 Task 80 协调 `web/app.js` 分批/虚拟化或局部更新。
4. 写后全量刷新：写 API 后固定 `loadLibrary(false)`，追加约 2 秒识别状态等待；批量删除首次反馈达到 3.8 秒。需 Task 80/00 协调前端复用写响应并延后独立状态刷新。
5. 大项目/导入同步工作：打开 67 页项目产生 67 ms Long Task；最小 1 页导入即约 12.35 秒。按钮已有上传忙碌反馈，但长流程需保持禁用和可见进度。

## 独立 RED 测试

- 新文件：`test_performance_pruning.py`。
- 测试：`CompositionPruningPerformanceTests.test_pruning_reuses_the_provided_library_snapshot`。
- RED 证据：当前 `prune_composition_sources()` 经 `normalize_asset_page_types()` -> `runtime_page_type_catalog()` 调用被禁止的 `read_library()`，按预期失败。
- GREEN 目标：只在 `prune_composition_sources()` 内新增一次 `page_catalog = build_page_type_catalog(library)`，并作为现有 `normalize_asset_page_types()` 的第 4 个位置参数或命名参数传入；不改函数签名、返回值、分类规则或其他函数。

## 按钮反馈基线（真实浏览器）

- 打开 67 页项目：约 151.3 ms，产生 67 ms Long Task。
- 页面类型识别：0.5 ms 内显示真实忙碌状态并禁用按钮；最终成功约 2,192 ms，主要被写后 `loadLibrary()` 的识别状态请求拖慢。
- 储存模式：0.8 ms 内显示忙碌状态，但按钮未禁用；最终成功约 2,318 ms，存在重复提交窗口。
- 批量删除 5 张：点击后没有忙碌文本、按钮也未禁用；首次反馈直到约 3,785 ms，最终约 3,900 ms。
- 批量删除延迟由写 API 约 1.28 秒 + 写后 `loadLibrary()` 中识别状态约 2.0 秒 + 全量图库渲染共同构成。

## 全库写拆分

- 787 项库 `deepcopy` 中位数约 20.0 ms。
- `_merge_live_asset_review_fields` 中位数约 15.2 ms；该人工决策并发保护不是 1.3 秒瓶颈，必须保留。
- 带缩进 JSON 序列化中位数约 36.6 ms，I 盘临时写入约 4.3 ms；紧凑序列化仅约 8.5 ms，但改变持久化格式，不作为首选。
- 上述通用写阶段合计不足 80 ms，说明 1.28-1.35 秒主要来自写前业务扫描；`prune_composition_sources`、taxonomy/记忆更新和项目计数是下一层剖析对象。

## 后台热点确认

- `prune_composition_sources()` 3 次：782.2 / 928.8 / 934.0 ms，中位数 928.8 ms。
- 同一数据下 `ensure_asset_taxonomy()` 中位数 19.7 ms，`refresh_project_counts()` 0.08 ms，`sync_asset_library_scope()` 0.04 ms，完整 `write_library()` 99.6 ms。
- `prune_composition_sources()` 对每个 source 调用 `normalize_asset_page_types()` 时没有传入已有 page catalog，导致 `runtime_page_type_catalog()` 重读/深拷贝整库；多个 source 累积成近 1 秒。
- 可独立修复：在 `prune_composition_sources()` 入口从当前 `library` 构建一次 catalog，并传给每个 source 的规范化调用。该改动不改变分类、过滤或 API 返回，仅消除重复只读计算。
- 预期收益：该函数低于 50 ms；保存分类、批量删除和单图 PATCH 从约 1.28-1.35 秒降至约 0.2-0.4 秒。

## 真实浏览器基线（系统 Chrome，1440x900）

- 初始页面总墙钟时间约 3,565 ms；观察到 628 ms Long Task。
- `/api/library`: TTFB 74.5 ms，总耗时 87.6 ms，约 1,431,062 bytes transfer。
- `/api/recognition/status`: TTFB 2,101.6 ms，总耗时 2,103.3 ms，是初始并行加载的尾部瓶颈。
- `/api/composition`: TTFB 95.2 ms，总耗时 96.7 ms。
- 切入图库渲染 225 张卡片：到双 rAF 后约 219.7 ms，出现 57 ms 和 87 ms 两个 Long Task。
- 连续 5 次完整 `renderAssets()` 同步耗时：55.3 / 56.7 / 59.1 / 57.7 / 58.4 ms，全部超过 50 ms 门槛。
- 图片文件缺失不影响上述 DOM 构造基线；因此真实图片解码只会增加额外负担，不会推翻已发现的长任务。

## 识别状态根因

- `/api/recognition/status` 每次同步调用 `get_local_vision_status()`。
- `get_local_vision_status()` 每次对 `COMFY_VISION_URL/health` 执行最长 2 秒的阻塞 `urlopen()`，没有状态缓存或后台刷新。
- `loadLibrary()` 使用 `Promise.all` 等待该接口，因此即使 library 和 composition 已返回，初始 UI 更新仍被最慢的本地模型健康检查阻塞。
- 这解释了浏览器测得约 2.10 秒 TTFB；需要重复调用确认稳定性，并评估前端解耦或后端异步/缓存方案的行为风险。
- 直接重复 5 次 `get_recognition_status()`：2026.1 / 2006.0 / 2006.8 / 2008.4 / 2000.6 ms，中位数 2006.8 ms；每次都稳定命中 2 秒级阻塞。
- 返回结果显示本地模型文件可用但 worker 未运行；慢延迟不是识别计算，而是健康检查等待。
