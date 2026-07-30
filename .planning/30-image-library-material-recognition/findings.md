# Task 30 发现

## 当前调用链

- PPT 提取在 `extract_pptx()` 创建全部图片资产；原始文件写入 `workspace_data/assets`，资产记录进入 `library.json`。
- 识别候选由 `recognition_candidates()` 过滤，方案制作候选由 `compositionIndexedAssets()`/`compositionSlotCandidates()` 继续过滤。
- 页面分类保存后会调用 `route_effect_page_assets()` 或 `unroute_effect_page_assets()`；Task 20 的 `page_classification_role()` 是稳定角色契约。
- `commit_recognition_draft()` 与手动分类更新是正式分类写入点，必须在这两处统一应用排除策略。

## 策略解释

- `effect`：保留为 `空间效果图` / 风格档案，仍可从风格档案查看，但不混入普通素材候选。
- `cover`、`project-info`：保留页面原图和资产记录供页面查看，但标记为非可用资料，不进入识别与方案制作候选。
- `classified`：按现有分类流程继续保留。
- `pending`：保持待确认，不自动保存为可用素材。
- 字体/文字阴影：仅标记 `excluded=true`、`classification_source=content-rule`，不删除原始文件。

## 待验证边界

- 页面角色应覆盖完整命名、效果图页、封面/封底、无 YYY 的项目资料和待确认。
- 文字阴影规则必须只命中特征明确的小面积文字图，不误伤家具、效果图或普通版式中的真实产品图。

## 2026-07-29 透明文字渲染图

- 现有截图素材是 `stored-shape` PNG，RGB 三通道全黑、透明度最高约 95-112，且 `slide_area` 很小；旧规则只看分类字段所以漏掉。
- 新规则要求 `filled_shape_asset`、`slide_area <= 0.06`、RGB 最大值不超过 8、alpha 最大值不超过 180、平均透明度/最大透明度不超过 0.2；不满足则保留待确认。
- 文字/阴影素材标记 `excluded=true`、`classification_source=content-rule` 并保留文件；`manual`、`manual-review`、`manual-delete`、`manual-page-delete` 不被覆盖。
- 连续单组件的大块阴影会被拒绝为文字；只有多个独立字形，或很小的单字，才会命中。
