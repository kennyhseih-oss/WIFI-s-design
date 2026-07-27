# Mur Design 方案生成与即时预览 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task with checkpoints.

**Goal:** 让方案制作按模板槽位自动生成有变化的组合，替换立即更新预览，并在明确确认后才允许导出。

**Architecture:** 后端增加轻量候选筛选、槽位覆盖和缩略图叠加预览；前端在一次图库加载后建立素材索引，页面状态只保存槽位映射、锁定和变体序号。PUT 与 preview 共用规范化逻辑，export 继续复用精确 PPT 几何并增加确认门禁。

**Tech Stack:** Python stdlib HTTP server, `python-pptx`, Pillow, vanilla JavaScript/CSS, unittest and Node assertion tests.

---

### Task 1: 槽位分配的失败测试

**Files:**
- Modify: `test_template_composition.py`
- Modify: `test_composition_export_ui.js`

- [ ] **Step 1: Add backend tests for variation, overrides, and page filtering**

新增测试断言：候选素材多于模板原图时，`suggest_composition_page` 不优先使用模板原图；`slot_assignments` 覆盖指定槽位；不适用页面的图片不会被选中。

- [ ] **Step 2: Add backend test for preview plan output**

断言预览计划含 `preview_url`、`slot_assignments` 和 `variation`。

- [ ] **Step 3: Run tests and verify expected failures**

Run: `python -m unittest test_template_composition.py -v`
Expected: FAIL because the suggestion and preview helpers do not exist.

- [ ] **Step 4: Add frontend tests for confirmation gate**

断言 `compositionCanExport` 在 `confirmed=false` 时返回 false，在有效页面且已确认时返回 true。

- [ ] **Step 5: Run frontend test and verify it fails**

Run: `node test_composition_export_ui.js`
Expected: FAIL because the helper does not accept confirmation state.

### Task 2: 后端轻量候选与槽位覆盖

**Files:**
- Modify: `server.py:622-713`
- Modify: `test_template_composition.py`

- [ ] **Step 1: Implement `slot_path_key` and explicit slot override support**

扩展 `assign_assets_to_template_slots(slots, assets, slot_overrides=None)`，保留旧调用兼容；显式槽位映射优先，映射素材不满足类别时忽略并回退到正常匹配。

- [ ] **Step 2: Implement `composition_asset_is_allowed`**

集中校验排除项、风格档案、保存状态、页面用途和一级/子类别，所有 composition API 复用它。

- [ ] **Step 3: Implement deterministic `suggest_composition_page`**

按模板槽位类别筛选候选，排除模板原图优先，使用 `variation + slot_index` 轮换候选；候选不足时才回退到源素材，返回去重后的 `sources` 和 `slot_assignments`。

- [ ] **Step 4: Update export plan to consume slot assignments**

`build_composition_export_plan` 把页面 `slot_assignments` 中的素材加入候选，并将映射传入槽位分配器；不改变现有 PPT 几何替换逻辑。

- [ ] **Step 5: Run backend tests**

Run: `python -m unittest test_template_composition.py -v`
Expected: PASS.

### Task 3: 预览生成与确认门禁

**Files:**
- Modify: `server.py` near composition helpers and `AppHandler.do_POST`
- Modify: `test_template_composition.py`

- [ ] **Step 1: Implement lightweight Pillow preview**

从模板页面原始缩略图开始，按槽位归一化坐标叠加候选素材，使用 `cover/contain` 适配并写入稳定哈希文件名，失败时返回原预览。

- [ ] **Step 2: Implement shared composition normalization**

抽取 PUT 当前页面规范化逻辑，加入 `variation`、`locked_slots`、`slot_assignments`，并在空 sources 时自动建议素材。

- [ ] **Step 3: Add `POST /api/composition/preview`**

预览接口只处理草稿、不写图库，返回规范化页面、槽位分配和预览 URL。

- [ ] **Step 4: Require confirmed export**

导出 POST 读取 JSON，`confirmed` 非 true 时返回 409；确认后重新从持久化图库构建导出计划。

- [ ] **Step 5: Add tests for confirmation rejection**

直接调用确认校验 helper，覆盖 false/true 两种状态。

### Task 4: 前端索引、预览和替换面板

**Files:**
- Modify: `web/app.js:35-45, 975-1120, 1660-1685`
- Modify: `web/index.html:114-128`
- Modify: `web/app.css:325-360`
- Modify: `test_composition_export_ui.js`

- [ ] **Step 1: Add composition state and in-memory asset index**

加载图库后建立 `Map`，按页面用途、类别和具体类型分组；候选渲染只取当前页和当前槽位的前 60 个缩略图，图片使用 lazy loading。

- [ ] **Step 2: Replace checkbox list with preview editor**

每页显示预览图、槽位按钮、替换面板、风格筛选、重新搭配本页、确认状态；保留模板页选择和删除页。

- [ ] **Step 3: Wire immediate preview requests**

模板页变更、替换、锁定、解锁和重新搭配后先调用 preview，再更新本地页面和持久化 composition；请求期间只禁用当前页操作。

- [ ] **Step 4: Add export confirmation gate**

导出按钮改为“确认并导出 PPT”，未确认或预览失败时禁用；确认后发送 `{confirmed:true}`，成功后下载文件并保持预览状态。

- [ ] **Step 5: Run frontend tests**

Run: `node test_composition_export_ui.js`
Expected: PASS.

### Task 5: 回归与性能核验

**Files:**
- Modify: `.planning/generation-variation-2026-07-26/progress.md`

- [ ] **Step 1: Run full Python tests**

Run: `python -m unittest discover -v`

- [ ] **Step 2: Run browser smoke test**

启动 `python server.py`，打开方案制作，选模板页、重新搭配、替换一个单品，确认预览即时变化且未确认时导出禁用。

- [ ] **Step 3: Measure candidate interaction**

在浏览器网络面板确认替换候选不触发 `/api/library`；记录 preview 响应时间和首次替换时间。

- [ ] **Step 4: Generate confirmed PPT**

确认后导出至少两页，检查页数、槽位类别、图片比例和锁定槽位保持情况。

- [ ] **Step 5: Update progress and report evidence**

记录测试输出、预览响应时间、导出文件路径和任何未完成项。
