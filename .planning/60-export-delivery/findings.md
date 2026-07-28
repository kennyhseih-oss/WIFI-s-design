# Findings｜60-export-delivery

## 已确认

- 当前工作区为独立 `task/60-export-delivery` worktree；本任务不得自行合并或提交。
- 项目治理要求功能任务只更新自己的 `.planning/60-export-delivery/`，不覆盖根目录全局记录。
- 交接中列出的核心实现文件为 `server.py`、`web/app.js`、`web/app.css`；相关测试至少包括 `test_composition_export_ui.js`、`test_template_composition.py`。
- 交接记录指出当前产品已有模板选择、逐页制作、槽位替换、确认后导出，以及预览比例恢复逻辑；尚未解决的整体透视元数据问题不属于本任务默认范围。
- 正式数据、输出、缓存和大体积临时文件不应进入 Git；临时导出优先使用 `I:\Codex镜像\codex临时文件`。
- 后端预览/导出关键函数位于 `server.py`：`resize_preview_canvas_to_template_ratio`、`render_composition_previews`、`build_composition_export_plan`、`export_composition_pptx`。
- HTTP 路由提供 `/api/composition/preview`、`/api/composition/export`，并通过 `/media/previews/`、`/media/exports/` 读取生成文件。
- 前端 `web/app.js` 的 `requestCompositionPreview()` 在预览返回后调用 `persistComposition(true)`；`exportCompositionPpt()` 只有在 `compositionCanExport(...)` 为真且用户确认后才请求导出。
- 现有 `test_composition_export_ui.js` 仅验证导出门槛 helper；`test_template_composition.py` 覆盖模板导出、预览比例恢复、导出计划拒绝空素材、未分配图片保留及显式确认等单元/集成行为。
- 本轮实现新增 `composition_asset_is_export_blocked` 与 `validate_composition_export_delivery`；导出计划阻断待确认素材，PPTX 交付检查验证 ZIP、可读性、页数、文件大小和 SHA-256。
- 前端 `compositionCanExport` 现在要求每页有预览 URL、有效素材且无待确认/阻断标记；预览容器沿用页面透视比例，图片使用 `contain` 避免 1.414:1 页面被 16:9 裁切。
- 前端在已有素材清单可用时也会阻断不存在的素材 ID；后端仍以实际素材文件存在性作为最终门槛。
- PowerPoint COM 备用渲染成功生成 3 张测试页并逐页检查；presentation skill 的 artifact-tool 渲染因运行时缺少 `@oai/artifact-tool/package.json` 失败，`slides_test.py` 因同一依赖无法完成，属于环境限制而非代码测试失败。

## 待读取/待核验

- 预览接口与前端预览渲染路径
- PPT/PNG 导出接口、交付文件命名与输出清单
- 导出测试的正常、边界、异常覆盖
- 当前 worktree 的干净状态及是否已有未提交变更
- 导出路由返回的交付文件命名、下载响应和失败清理行为
- 预览生成失败、空页、缺失模板/素材、重复请求等异常路径

## 边界

本记录只服务预览、导出、PPT 交付和交付前检查，不承担页面分类、图片识别、正式数据迁移或素材库治理。
