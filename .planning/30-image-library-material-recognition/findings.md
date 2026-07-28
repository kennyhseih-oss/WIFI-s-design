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
