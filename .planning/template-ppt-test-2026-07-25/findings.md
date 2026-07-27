# 三页模板学习与 PPT 测试发现

## 已知数据

- 原方案：`workspace_data/originals/59c069f9c899422e9b00279f9d1117cf_HWCD20260107东航4_地块公寓软装方案.pptx`
- 原方案约 179MB，必须使用 I 盘保存渲染和中间产物。
- 当前 Mur Design 服务为 `http://127.0.0.1:8765/`。

## 待确认

- 3 个最适合作为模板学习样本的页面编号和页面类型。
- 模板学习记录是否完整包含图片框比例、位置、层级和分类槽位。
- 当前方案制作/导出接口能否生成恰好 3 页 PPT。

## 初步盘点

- 当前方案共 52 页，资料库 JSON 中有 274 个图片对象。
- 方案当前储存模式为 `assets`，尚未切换为模板保存；现有 `template_profile` 页面骨架存在，但页面 `elements` 为空，不能视为已完成模板学习。
- 前端已有 `POST /api/projects/{id}/template-recognition`，说明模板学习可以单独执行且不会改动图片资料。
- 方案制作已有整套模板选择、页面选择和图片勾选逻辑；还需确认服务端是否已有 PPT 导出接口。

## 接口结论

- `PATCH /api/projects/{id}/storage-mode` 可以限定 `template_page_numbers`，但当前 `POST /template-recognition` 会把选择覆盖成全部可见页面；若直接调用会学习 52 页，不符合本次 3 页测试。
- 当前 `/api/composition` 只保存方案制作页面配置，代码中没有 PPT 生成/下载接口或导出按钮。因此这次必须先验证 3 页模板学习数据，再使用保留原始 PPT 的模板跟随流程生成测试文件。
- 现有模板学习使用 `extract_template_profile` 记录每个形状的位置、尺寸、层级顺序和图片槽号，但还需核对它是否记录图片一级/子类别槽位。

## 候选模板页

- 第 12 页“故事线-家具意向”：15 张有效图片，包含底图、家具、灯具和艺术品，适合验证故事线页面槽位。
- 第 21 页“软装方案拼贴-客厅”：26 张有效图片，类别和图层最丰富，适合验证拼贴比例与前后层级。
- 第 22 页“饰品分析-客厅”：7 张有效图片，适合验证分析页的多图框布局。
- 这 3 页覆盖“故事线 -> 方案拼贴 -> 饰品分析”的标准顺序，作为本次测试默认选择。

## 数据缺口

- 当前 `template_shape_layout` 只记录 `kind/left/top/width/height/slot/text_sample`，没有形状 ID、宽高比、图层序号或图片分类槽位。
- 当前普通图片资产没有 `source_shape_key`，需要在模板学习时用原 PPT 图片内容哈希和来源页匹配已有资料库记录，不能依赖旧资产字段。

## 参考页视觉检查

- 第 12 页是故事线家具意向：一张淡化空间底图在最底层，上层分散放置吊灯、雕塑、单椅、茶几等透明单品；标题和说明文字必须保留，图片槽不能覆盖文字。
- 第 21 页是客厅软装拼贴：整页效果图式底图位于最底层，大量透明家具/灯具/艺术品按空间透视和前后关系叠放；这是检验比例、层级和透明 PNG 的关键模板。
- 两页都存在部分越界图片槽，属于源模板的构图手段；生成时需要保留可见裁切，但不能拉伸图片。

## PowerPoint 写入诊断

- 这台 Office 的 PowerPoint COM 可用于读取/渲染，但写入模式不稳定：设置 `Visible=false` 返回 `E_FAIL`，跨文件剪贴板返回 `RPC_E_SERVERFAULT`，无窗口演示文稿新增页或 `InsertFromFile` 返回 `DISP_E_BADINDEX`。
- 带窗口并最小化的 COM 探针同样无法新增空白页，因此停止 COM 写入路线。
- 生成端改为 Mur Design 内部的文件级 PPTX 处理：保留原演示文稿主题和选中页，删除其他页，再替换所选页图片。外部 Presentations 工具仍只负责最终渲染和 QA。

## 首次真实生成视觉问题

- 第 1 页整体结构接近参考，但部分图片槽仍为空；文字和 Logo 保留。
- 第 2 页出现巨大沙发覆盖背景，说明背景槽在没有可用背景素材时错误接收了家具图片。
- 第 3 页左侧背景变暗并影响标题可读性，说明删除原图片再新建图片会丢失源图片的裁切、透明度、蒙版和效果。
- 根因不是槽位坐标，而是生成器替换策略。下一版改为在原图片形状内部替换图片关系，并把新图片预处理为与槽位相同比例；这样可保留原形状的蒙版、透明度、图层、裁切框和组合关系。
## Recovery checkpoint

- The latest deliverable candidate was generated through Mur Design's `/api/composition/export` path, not by an external slide-authoring workflow.
- File: `workspace_data/exports/Mur Design-方案生成-20260725-233537.pptx`; reported export result: 3 slides, 33 replaced picture slots, about 5.42 seconds.
- Remaining work is visual inspection, any source-code correction required by that inspection, fresh generation, full tests, and delivery copy.
- Presentation QA requires full-size inspection of every exported slide. A contact sheet is useful only for deck-level flow and cannot replace per-slide checks for overlap, clipping, crop, masks, transparency, text wrapping, or broken images.
- The three test slides are template-following outputs. Their existing typography, text, masks, page chrome, and source composition must be preserved; only the intended image relationships may change.
- Visual QA punch list for this run: inspect overlap, edge clipping, low contrast, wrong crops, empty image slots, lost masks/transparency, incorrect z-order, text obstruction, and repeated/unmatched assets. Source fixes must be made in Mur Design's exporter and then regenerated.

## V3 visual QA

- Candidate file exists and is about 52.8 MB. The V3 render contains exactly three slide images.
- Contact-sheet inspection found a clear black rectangle at the lower-right of slide 3. This is a blocking visual defect until the full-size slide identifies its source.
- Slide 2 retains the template frame and typography but appears unusually sparse; several intended slots may be empty or visually tiny. Full-size comparison is required.
- Slide 1 is the closest overall match at contact-sheet scale, but crop, text obstruction, and slot completeness still require full-size inspection.
- Full-size slide 1 shows semantic slot mismatches: the fixed label `Ceiling Light` sits over a sculpture, while the fixed label `Armchair` sits over a ceiling-light image. Preserving template text while supplying category-incompatible assets is unacceptable; the exporter must bind assets to each learned slot's category, not merely to available page assets.
- Full-size slide 1 has no obvious black blocks or gross crop distortion. Text and page chrome are preserved.
- Full-size slide 2 confirms severe underfilling: only a few small objects occupy the right half and the composition has large unintended empty regions. This may be a source-template property or a matching/slot-consumption defect; comparison with original page 29 is required before changing code.
- Full-size slide 3 confirms the lower-right black rectangle is real and not a montage artifact. It sits in an image slot below the right-side composition and must be traced to the replacement asset or unsupported image encoding.
- Slide 3 otherwise preserves the background wash, title, editorial copy, rounded crops, and right-side composition, so the failure is localized rather than a whole-slide rendering failure.
- Existing temporary files include V1, V2, and V3 renders but no source-template page renders. The original pages 12, 29, and 22 must be rendered or extracted for an exact before/after comparison.

## Exporter trace points

- Source deck confirmed at `workspace_data/originals/59c069f9c899422e9b00279f9d1117cf_HWCD20260107东航4_地块公寓软装方案.pptx` (about 179.9 MB).
- Relevant Mur Design code paths are in `server.py`: slot matching near lines 576-654, image preprocessing near 666, shape lookup/replacement near 701-737, file-level export near 737-800, and template profile extraction near 2304.
- Root-cause investigation will trace each broken rendered slot backward through assignment selection, prepared media, and the original learned shape path.

## Initial code evidence

- `assign_assets_to_template_slots` currently assigns every available asset to the highest-scoring remaining slot even when the best score is zero or negative. There is no minimum compatibility gate. This directly permits a sculpture to fill a ceiling-light slot and a light to fill an armchair slot after exact matches are exhausted.
- Slot ordering is background-to-foreground, and each selected asset can be used only once. If a page supplies fewer or category-incompatible assets than slots, the current algorithm still consumes them instead of leaving incompatible slots unchanged/empty.
- Existing tests cover an ideal background/chair match but do not cover mismatched categories, missing categories, or a fully incompatible asset pool. A failing test must be added before changing this behavior.
- Image replacement preserves the original shape relationship/crop/effects. The black rectangle therefore likely originates in the selected source image or its prepared PNG, not from the shape being deleted/recreated in V3.
- Template extraction correctly records absolute geometry for group members, stable `shape_path`, aspect ratio, top-level layer index, full `layer_path`, and source taxonomy via `template_asset_for_shape` plus `infer_template_slot_role`.
- Learned slot metadata can still be wrong if `template_asset_for_shape` associates a PPT shape with the wrong library asset, especially on duplicate images or group members. That association logic is the next trace point.
- `template_asset_for_shape` attempts group-member key, single-member composite, exact `source_shape_key`, then blob hash. Within a match set it prioritizes non-excluded and manually classified assets. This is structurally reasonable but must be checked against the real learned profile.
- The latest V3 export scratch directory is `I:\Codex镜像\codex临时文件\mur-design-export-1bd3ca013a4d40cc92cc71e3731357d7`; its `export-plan.json` can identify the exact asset assigned to each defective slot and the prepared PNG behind the black rectangle.
- Real V3 plan confirms the matcher defect: after exact assets are consumed, page 1 slots 13-14 receive incompatible light/sculpture assets; page 2 furniture/art slots receive table, chair, art, plant, and even background assets regardless of required category. The underfilled/incorrect composition is caused by unconditional best-score assignment, not by PowerPoint rendering.
- Page 3 black block traces to prepared file `page-3-slot-3.png`, assigned from a `文字/版式元素 / 组合图中的摆件 / 装饰文字` asset into a slot with no learned taxonomy. The prepared PNG appears entirely black in visual inspection; alpha/pixel statistics and the original asset need inspection to determine whether it is opaque black or transparent content displayed against black.
- Pixel inspection resolves the ambiguity: the source and prepared slot-3 files are transparent RGBA images containing only black pixels. The prepared image has a mostly transparent canvas and a bounded opaque/partial-alpha region, so it is not an actually opaque black rectangle on disk.
- Because PowerPoint renders that transparent black artwork as a solid rectangle only after the relationship is replaced, the remaining likely causes are an incompatible target shape effect/mask or an unsuitable `文字/版式元素` asset being forced into an unknown group-member slot. The unconditional matcher is already sufficient to prevent this replacement.
- Several group-member slots on pages 2 and 3 have `待确认/其他` because template learning could not associate those child image shapes with library assets. These unknown slots must not accept arbitrary content automatically.

## Original-page comparison

- Existing full-resolution source renders were found for pages 12, 22, and 29; no new PowerPoint process is required. The command returned a nonzero status only because no live `POWERPNT` process was present, not because preview files were missing.
- Original page 12 proves the V3 slide-1 mismatch is introduced by learning/assignment: lamp belongs top-left, sculpture bottom-left, brown armchair center. V3 moved sculpture to top-left and lamp to center.
- Original page 29 is a dense, fully composed multifunction-room collage. V3's sparse slide 2 is a severe regression, not intentional template whitespace.
- The assignment cascade is now visible: early group-member slots with blank `template_source_asset_id` are processed before later known slots and consume assets that would have been exact matches. Every subsequent known slot then receives the next arbitrary asset. Slot priority and compatibility are both root causes.
- Original page 22 shows the lower-right element is a wide transparent handwritten signature, not a black rectangle. V3 preprocessing placed that same signature into a tall `contain` canvas because the learned group-member slot has the wrong/unknown association; the original crop/effect then renders it incorrectly.
- Therefore the black block and the broader matching failures share one root chain: unresolved group-member identity -> unknown slot -> arbitrary/processed assignment -> original group crop/effect applied to incompatible prepared canvas.
- The live profile shows many slots share one deduplicated `source_asset_id` (for example repeated chairs on page 29). The current one-use-only asset pool cannot reproduce those repeated occurrences, contradicting the project's deduplication rule that one library image must remember and support all source-page occurrences.
- Some source assets required by pages 12 and 29 were manually deleted and are correctly excluded (`53e...` on page 12; `083...`, `1ca...`, `2b5...` on page 29). They must not be restored or reused. Their slots should remain unfilled rather than accept an incompatible image.
- Page 12's deleted center armchair explains why V3 lacked the correct source for that slot. The bad behavior is replacing it with a lamp; the correct behavior is to leave/remove the slot.
- Page 29 cannot exactly reproduce the original because several visible source assets were manually deleted. Even after fixing matching it may remain incomplete, so final three-page demonstration should either explicitly show a partially filled template or use another intact learned page.
- The real Mur Design export endpoint accepts a plain POST with no payload, reloads `library.json`, calls `export_composition_pptx`, and returns the generated filename, media URL, slide count, and replacement count. This is the required path for V4 regeneration.

## V4 visual QA

- Contact-sheet comparison shows the root-cause fix worked: page 1 restores the lamp to `Ceiling Light` and sculpture to `Sculpture`; the deleted center armchair slot is left empty instead of receiving the wrong image.
- Page 2 now restores the background, rug, table, flowers, artwork, repeated layout elements, and books to their learned positions. It remains less complete than the source because the missing chairs/shelf assets were manually deleted, not because the matcher failed.
- Page 3 no longer contains the black rectangle. The unresolved signature/group-member slot is omitted instead of being filled with an incompatible prepared image.
- V4 is materially safer than V3, but every slide still requires full-size checks before delivery.
- Full-size V4 slide 1 has correct lamp/sculpture/table/chairs and preserved chrome, but the deleted center armchair leaves an orphan `Armchair` label and an obvious blank focal region. It is technically correct to respect deletion, but this page is not polished enough for the final demonstration.
- Full-size V4 slide 2 preserves all remaining assets without crop distortion or wrong categories, yet the manually deleted two chairs and shelf make the collage visibly incomplete. This page also should not be the final demonstration candidate.
- No new overlap, clipping, stretching, or black-block defects are visible on slides 1-2 after the matcher fix.
- Full-size V4 slide 3 is free of the black block and maintains the right-side composition, but the omitted unresolved group member leaves a blank second image area and the decorative signature is absent. It is also not strong enough for the final demonstration.
- Candidate scan across all 52 source pages found several pages with active assets and zero manual deletions. Higher-asset candidates include page 16 (4), page 25 (6), page 43 (4), page 49 (7), and page 51 (15, with one still pending). These are better candidates than pages 12/29/22 for a polished three-page test, pending visual and page-type inspection.
- Page 10 is an intact `故事线-风格解析` page with a stable editorial composition and no deleted assets. It is a better story-line template than page 12.
- Page 51 is an intact `软装方案拼贴-次卧室` page with a dense layered furniture collage, 15 active assets, and no manual deletions. It is a much stronger stress test for proportion, z-order, and repeated assets than page 29.
- Page 25 is visually strong but uses layered transparency, overlay typography, and a signature group similar to page 22; it is a riskier test of unresolved group-member identity.
- Page 49 is an intact `饰品分析-主卧卫生间` composition with 7 active assets, no deletions, clear large-image ratios, and only one composite. It is the safer analysis-page candidate.
- Final replacement candidate set: page 10 (`故事线-风格解析`), page 51 (`软装方案拼贴-次卧室`), page 49 (`饰品分析-主卧卫生间`). This preserves the desired story -> collage -> analysis progression while avoiding manually deleted source assets.
- Mur Design's template-recognition API learns exactly the current `template_page_numbers`, attaches the user's manual page labels, and does not run image recognition. The composition API then validates generated pages against that learned selection.
- Safe API sequence for the new candidates is: PATCH project storage mode with `mode=template` and slide numbers `[10,51,49]`; POST template-recognition; PUT three composition pages with only eligible source IDs from their matching page types; POST export.

## V5 visual QA

- Contact-sheet review shows all three intact replacement templates rendered without black blocks, obvious cross-category swaps, text overlap, or gross crop distortion.
- Slide 1 closely retains the original editorial style-analysis composition.
- Slide 3 closely retains the bathroom analysis composition.
- Slide 2 retains the main bed, rug, bench, table/chair, artwork, flowers, and cabinet, but its architectural background slot was unresolved and therefore omitted; full-size review is needed to decide whether the clean blank background is acceptable or still too incomplete.
- Full-size V5 slide 1 passes visual inspection: source composition, crops, transparency, bottom text band, frame layering, and margins are intact; no visible overlap or missing focal content.
- Full-size V5 slide 2 does not pass: the unresolved main grouped bed/background slot was removed, leaving the bed-tail bench enlarged as the central focal object and making the composition semantically wrong despite correct category matching. The unknown group slot must be linked to its composite source asset or page 51 must be replaced.
- Full-size V5 slide 3 passes visual inspection: its bathroom focal image, accessory images, wall light, masks, text, margins, and z-order remain coherent with no black blocks or missing focal content.
- Page 51's missing main background maps to unknown group member `slide-51-group-9:member-1` with a large 52.5% slide area. The live library contains one unlinked active single-member composite background asset (`3e6...`, 57.5% area) whose canonical `group_id` is from page 50 because deduplication retained the first occurrence's group metadata.
- This exposes a second deduplication bug: repeated images remember `source_pages`, but template learning cannot resolve their per-page group identity when the canonical asset's `group_id` belongs to an earlier occurrence. A bounded single-member composite fallback can repair this without overriding manual classification or restoring deleted assets.
- `asset_source_pages` derives later-page membership from structured `source_occurrences`, not the legacy `source_pages` list alone. The first regression fixture omitted `source_occurrences`, so it failed before reaching the new fallback and did not accurately model the live asset. The production change must be temporarily removed, the fixture corrected, and RED re-established before implementation.
- After the bounded dedup fallback, relearning correctly resolves page 49's large background and page 51's main background, but it also incorrectly assigns that same large background to page 51's tiny unresolved group member. The fallback needs normalized-area compatibility, not only candidate uniqueness.
- Real geometry gives a clean discriminator: page 51 background slot area is about 0.525 vs asset 0.575 (close); the unrelated small slot is about 0.013 (far). Page 49 background is 0.471 vs asset 0.488 (close).

## V6 visual QA

- Contact-sheet review remains free of black blocks, category swaps, and obvious overlap on all three slides.
- Slide 2 now includes the learned architectural background, but it is intentionally very pale and difficult to judge at contact-sheet scale; full-size comparison is required.
- Slides 1 and 3 are visually unchanged or improved from their already passing V5 versions.
- Full-size V6 slide 1 still passes unchanged.
- V6 slide 2 correctly restores the pale architectural background, proving the cross-page dedup fix. It still lacks the large central bed from the source template. The remaining bed is part of a multi-member PPT group saved in the library as one composite PNG, while the template currently learns/replaces its child picture shapes. This is a separate group-composite limitation, not the dedup background bug.
- The V6 slide-2 collage is still not acceptable as the final demonstration because the central furniture hierarchy differs materially from the original.
- Full-size V6 slide 3 passes and preserves the additional left background layer without introducing overlap or crop defects.
- Source page 35 (`软装方案拼贴-女孩房`, inferred from the manual label) is a dense, visually complete collage with a large bed composition plus a separate console composition. It has 23 active assets and only one deleted asset, making it a possible replacement for page 51 if the deleted item is not focal.
- Source page 37 is `软装方案拼贴-多功能室`, with 20 active assets and only one manually deleted tiny near-edge image (1.46% slide area, likely the lower-right floor-plan thumbnail). Its main collage remains complete and it has fewer composites than page 35, so page 37 is the preferred replacement for page 51.
- Page 35's only deletion is likewise a small near-edge image (2.23% area), but its two composites make it a slightly riskier generator test than page 37.
- Page 37 profile confirms it is suitable: all 20 active unique sources are linked; two repeated source IDs are correctly learned for multiple occurrences; the only two unknown group children sit fully off-canvas at negative left coordinates and should not affect the rendered main composition.

## V7 visual QA

- Contact-sheet review shows a visually complete page-37 study-room collage: bookshelves, wall panels, pendant, artwork, table, flowers, two chairs, rug, and background are all present at the learned scale and z-order.
- The missing one API-filtered unique source is not visibly removing any focal object at contact-sheet scale; likely impact is limited to the manually removed/minor near-edge element, but exact source-ID audit is still required.
- Slides 1 and 3 remain unchanged and pass at contact-sheet scale.
- Full-size V7 slide 1 passes: no new differences from the verified V6/V5 render.
- Full-size V7 slide 2 passes: all focal study-room elements preserve their source scale, crop, overlap, transparency, and front-to-back order. The lower-right floor-plan thumbnail is absent because it was manually deleted; the remaining slide is still balanced and complete.
- No text is clipped or obscured, and the two repeated source assets appear in all learned occurrences, confirming deduplicated reuse works in a real collage.
- Full-size V7 slide 3 passes unchanged.
- Exact source-ID audit confirms the only page-37 source rejected by the composition API is `f902...`, explicitly marked `manual-delete`, 1.46% slide area, near-edge. No active or focal material was lost, and the generator correctly respected the user's deletion.
- The presentation QA helper resolves its runtime from `process.env.HOME`; Windows did not provide `HOME`, so it incorrectly used the project directory. Setting `HOME=C:\Users\Administrator` should point its third attempt to the actual bundled artifact-tool package.
- Third `slides_test.py` attempt completed successfully and reported overflow on slides 2 and 3. Its grey-padded renders show the normal 16:9 canvas is correct; flagged content consists of source-template images positioned outside or partly beyond the canvas for clipping/composition, visible only in the expanded QA canvas.
- Independent recursive structure verification passed: valid ZIP, exactly 3 slide XML parts, no placeholder tokens, 32 replaced image shapes counted recursively as `[4, 21, 7]`.
- The normal PowerPoint renders already inspected do not show the overflow content because slideshow clipping works as intended. A geometry comparison against source pages 37 and 49 is required to classify the warning as inherited rather than introduced.
- Geometry comparison passed for every retained shape on all three slides: zero new shape paths and zero geometry changes versus source pages 10, 37, and 49. The overflow warning is inherited source-template geometry, not introduced by Mur Design.
