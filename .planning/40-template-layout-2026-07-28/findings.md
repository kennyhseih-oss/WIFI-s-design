# Findings｜40 模板学习与版式结构

## 已确认

- `handoff.md` 指向 `server.py`、`web/app.js`/`web/app.css`、`test_template_composition.py` 为模板与组合主入口；当前样张包含模板页 10/37/49。
- `server.py` 已有 `extract_template_profile`、`infer_template_slot_role`、`derive_template_perspective_metadata`、模板资产匹配与 `normalize_composition_pages` 链路。
- 模板页面布局已有 `layout.perspective`，包含画布比例、地面槽、地面锚点和按层级排序的 `depth_order`；旧模板读取时会运行时补齐。
- 透视元数据已贯通模板提取、旧数据兼容、组合规范化、预览返回和导出计划，但不改变现有图片替换几何。
- 已知样张结论：客厅层级基本成立；次卧存在被误识别为地面/地毯的家具组合槽；真实四点透视仍未引入。
- 已知修复方向：模板槽位语义应作为唯一门禁；删除具体类型失败后的一级类别回退；旋转组合槽方向/比例不兼容时保留模板原图。
- `derive_template_perspective_metadata` 只把 `required_category == "地毯"` 的图片槽纳入 `ground_slots`，地面锚点取最低层级/最靠下槽位；它明确声明“不转换像素”。
- `template_shape_layout` 保存归一化几何、宽高比、`shape_path`、`layer_path`、`layer_index` 和 `rotation`；`iter_template_shapes` 递归处理组内子形状并计算绝对框。
- `template_asset_for_shape` 对组成员拒绝多成员组合资产，支持同组单成员与受面积比例约束的跨页去重回退；`extract_template_profile` 对 PPT/PDF 统一产出 `layout.perspective`。
- `normalize_composition_pages` 与 `build_composition_export_plan` 会从模板 profile 复制透视元数据，但槽位分配仍由现有素材匹配器完成；模板数据写回和最终导出属于相邻边界。
- PDF 模板 profile 现在为每个图片槽补齐 `aspect_ratio`、`shape_path`、`layer_index`、`layer_path` 和 `rotation`，并继续保留页面画布宽高与 `canvas_aspect_ratio`。
- 重新选择模板页时，`set_project_storage_mode(..., "template", slide_numbers)` 现在把现有 `template_profile.slides` 裁剪到最新有效选择并同步 `slide_count`；不会把旧页与新页做并集，也不会凭空创建未学习的页。

## 待 `00` 指令后确认

- 是否先修正次卧槽位语义与组合槽保护，再扩展透视/锚点模型。
- 是否需要新增模板学习黄金样例或仅复用现有 PPT/内存副本测试。
- 页面级透视元数据的目标是否止于描述与兼容，还是要进入真实四点变换。
