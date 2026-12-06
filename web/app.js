let CATEGORIES = [
  "方案背景/氛围", "家具", "灯具", "饰品", "艺术品", "花艺绿植", "材质/面料",
  "故事线意向图", "意向图", "人物/品牌故事", "平面分析图", "主题意向图", "空间效果图", "文字/版式元素", "待确认",
];
let PAGE_TYPES = [
  ["story", "故事线"], ["living-room", "客厅软装拼贴"], ["dining-room", "餐厅软装拼贴"],
  ["bedroom", "卧室软装拼贴"], ["furniture-list", "家具清单"], ["accessory-list", "饰品清单"],
  ["material-board", "材质/面料"], ["rendering", "空间效果图"], ["plan", "平面分析"],
  ["cover", "封面/分隔页"], ["other", "其他/待确认"],
];
let OBJECT_TYPES = {
  "家具": ["单人沙发", "双人沙发", "三人沙发", "转角沙发", "沙发", "休闲椅", "餐椅", "书椅", "单椅", "茶几", "边几", "餐桌", "书桌", "床", "床头柜", "电视柜", "柜类", "凳子", "屏风", "其他家具"],
  "灯具": ["吊灯", "落地灯", "台灯", "壁灯", "吸顶灯", "射灯", "线性灯", "其他灯具"],
  "饰品": ["摆件", "器皿", "托盘", "烛台", "镜子", "靠垫", "地毯", "其他饰品"],
  "艺术品": ["挂画", "雕塑", "摄影作品", "艺术装置", "其他艺术品"],
  "花艺绿植": ["花艺", "盆栽", "大型绿植", "枝叶", "其他绿植"],
  "材质/面料": ["石材", "木材", "金属", "玻璃", "皮革", "面料", "窗帘", "地毯材质", "其他材质"],
  "意向图": ["空间意向", "色彩意向", "生活方式", "其他意向"],
  "故事线意向图": ["故事线画面", "人物场景", "生活方式", "其他故事意向"],
  "主题意向图": ["主题画面", "概念图", "色彩意向", "其他主题意向"],
  "方案背景/氛围": ["氛围图", "场景底图", "生活方式", "其他氛围"],
  "人物/品牌故事": ["人物", "品牌历史", "设计师", "艺术家", "其他品牌故事"],
  "平面分析图": ["平面图", "动线图", "功能分析", "其他平面分析"],
  "文字/版式元素": ["标题文字", "装饰文字", "版式装饰", "其他版式元素"],
  "空间效果图": ["客厅效果图", "餐厅效果图", "卧室效果图", "其他空间效果图"],
};
let SYSTEM_CATEGORIES = new Set(["方案背景/氛围", "家具", "灯具", "饰品", "艺术品", "花艺绿植", "材质/面料", "故事线意向图", "意向图", "人物/品牌故事", "平面分析图", "主题意向图", "空间效果图", "公司Logo", "文字/版式元素", "待确认"]);

const state = {
  library: { projects: [], assets: [] },
  recognition: {
    local: { available: false, model: "Qwen3-VL-4B-Instruct", reason: "正在检查本地模型" },
    cloud: { available: true, configured: {}, providers: [] },
  },
  selectedFile: null,
  activeProjectId: null,
  activeJobId: null,
  pageNameRecognition: { projectId: null, status: "idle", error: "", result: null },
  recognitionBatchSize: 10,
  recognitionPendingOnly: true,
  selectedAssetIds: new Set(),
  assetTab: "pending",
  compositionTemplateProjectId: "",
  compositionPages: [],
  compositionConfirmed: false,
  compositionPreviewBusy: false,
  compositionPreviewError: "",
  compositionReplacement: null,
  compositionAssetIndex: new Map(),
  view: "overview",
};

const viewerState = { scale: 1, x: 0, y: 0, dragging: false, pointerX: 0, pointerY: 0 };
let taxonomyDragState = null;
let pagePrefixReturnFocus = null;
const dialogState = { element: null, returnFocus: null, handler: null };

function rebuildCompositionAssetIndex() {
  const index = new Map();
  const assetsById = new Map((state.library.assets || []).map((asset) => [String(asset.id || ""), asset]));
  (state.library.assets || []).forEach((asset) => {
    if (asset.excluded || isStyleReferenceAsset(asset)) return;
    const representative = assetsById.get(String(asset.duplicate_of || ""));
    if (representative && !asset.classification_source?.startsWith("manual") && !representative.excluded) return;
    if (!assetIsStored(asset)) return;
    const pageTypes = assetPageTypes(asset);
    pageTypes.forEach((pageType) => {
      if (!index.has(pageType)) index.set(pageType, []);
      index.get(pageType).push(asset);
    });
  });
  index.forEach((assets, pageType) => {
    index.set(pageType, assets.sort((a, b) => String(a.id).localeCompare(String(b.id))));
  });
  state.compositionAssetIndex = index;
}

function compositionIndexedAssets(pageType) {
  return state.compositionAssetIndex.get(pageType) || [];
}

function applyTaxonomy(taxonomy) {
  if (!taxonomy || !Array.isArray(taxonomy.categories)) return;
  CATEGORIES = [...new Set(taxonomy.categories.map((item) => String(item).trim()).filter(Boolean))];
  OBJECT_TYPES = Object.fromEntries(Object.entries(taxonomy.object_types || {}).map(([category, values]) => [category, Array.isArray(values) ? [...new Set(values.map((item) => String(item).trim()).filter(Boolean))] : []]));
  SYSTEM_CATEGORIES = new Set(Array.isArray(taxonomy.system_categories) ? taxonomy.system_categories : CATEGORIES.filter((category) => SYSTEM_CATEGORIES.has(category)));
}

function applyPageTypes(pageTypes) {
  if (!Array.isArray(pageTypes)) return;
  const normalized = pageTypes.map((item) => {
    if (Array.isArray(item)) return [String(item[0] || item[1] || ""), String(item[1] || item[0] || "")];
    const label = String(item?.label || item?.key || item || "").trim();
    return [label, label];
  }).filter(([key, label]) => key && label);
  if (normalized.length) PAGE_TYPES = [...new Map(normalized.map((item) => [item[0], item])).values()];
}

const $ = (selector) => document.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

function debounceAction(callback, delay = 120) {
  let timer = null;
  return (...args) => {
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      callback(...args);
    }, delay);
  };
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function pageNamePrefixes() {
  return Array.isArray(state.library.page_name_prefixes) ? state.library.page_name_prefixes : [];
}

function pageClassificationMemory() {
  return Array.isArray(state.library.classification_memory) ? state.library.classification_memory : [];
}

function splitPageName(label, prefixes = pageNamePrefixes()) {
  const normalized = String(label || "").trim();
  const exception = prefixes.find((item) => item.allow_without_suffix && item.name === normalized);
  if (exception) return { prefixId: String(exception.id), suffix: "", exception: true };
  const prefix = [...prefixes]
    .filter((item) => normalized.startsWith(`${item.name}-`))
    .sort((left, right) => String(right.name).length - String(left.name).length)[0];
  if (!prefix) return { prefixId: "", suffix: "", exception: false };
  return {
    prefixId: String(prefix.id),
    suffix: normalized.slice(String(prefix.name).length + 1).trim(),
    exception: Boolean(prefix.allow_without_suffix),
  };
}

function buildPageNamePayload(prefixId, suffix, prefixes = pageNamePrefixes()) {
  const prefix = prefixes.find((item) => String(item.id) === String(prefixId));
  if (!prefix) throw new Error("没有找到页面类型，请先新建页面类型");
  const normalizedSuffix = String(suffix || "").trim();
  if (!prefix.allow_without_suffix && !normalizedSuffix) throw new Error("请填写细节类型");
  return { prefix_id: String(prefix.id), suffix: prefix.allow_without_suffix ? "" : normalizedSuffix };
}

function pageNameSuffixes(prefixId, prefixes = pageNamePrefixes(), memory = pageClassificationMemory()) {
  const normalizedPrefixId = String(prefixId || "");
  const suffixes = [];
  for (const item of Array.isArray(memory) ? memory : []) {
    const parsed = splitPageName(item?.label, prefixes);
    const itemPrefixId = String(item?.prefix_id || parsed.prefixId || "");
    const suffix = String(item?.suffix || parsed.suffix || "").trim();
    if (itemPrefixId === normalizedPrefixId && suffix) suffixes.push(suffix);
  }
  return [...new Set(suffixes)].sort((left, right) => left.localeCompare(right, "zh-CN"));
}

function pageNameSuffixOptionsHtml(prefixId, selectedSuffix = "", prefixes = pageNamePrefixes(), memory = pageClassificationMemory()) {
  const selected = String(selectedSuffix || "").trim();
  const options = pageNameSuffixes(prefixId, prefixes, memory)
    .map((suffix) => `<option value="${escapeHtml(suffix)}" ${suffix === selected ? "selected" : ""}>${escapeHtml(suffix)}</option>`)
    .join("");
  return `<option value="">选择已有细节类型</option>${options}`;
}

function pageNameStatus(slide) {
  const label = String(slide?.classification?.label || "").trim();
  return label && !["待确认", "其他/待确认"].includes(label) ? "已保存" : "待确认";
}

function pageNameEditorHtml(slide, prefixes = pageNamePrefixes(), memory = pageClassificationMemory(), projectId = "", slideNumber = 0, initiallyHidden = false) {
  const formalLabel = String(slide?.classification?.label || "").trim();
  const hasFormalName = formalLabel && !["待确认", "其他/待确认"].includes(formalLabel);
  const selectedLabel = hasFormalName ? formalLabel : slide?.classification_candidate?.label || formalLabel;
  const parts = splitPageName(selectedLabel, prefixes);
  const options = `<option value="" ${parts.prefixId ? "" : "selected"}>选择页面类型</option>${prefixes.map((item) => `<option value="${escapeHtml(item.id)}" ${String(item.id) === parts.prefixId ? "selected" : ""}>${escapeHtml(item.name)}</option>`).join("")}`;
  const selectedPrefix = prefixes.find((item) => String(item.id) === parts.prefixId);
  const suffixHidden = Boolean(selectedPrefix?.allow_without_suffix);
  const suffixOptions = pageNameSuffixOptionsHtml(parts.prefixId, parts.suffix, prefixes, memory);
  const editorId = `page-name-editor-${String(projectId || "project").replace(/[^a-zA-Z0-9_-]/g, "-")}-${Number(slideNumber) || 0}`;
  return `<div id="${escapeHtml(editorId)}" class="page-name-editor ${suffixHidden ? "is-fixed" : ""}" data-page-name-editor data-project="${escapeHtml(projectId)}" data-slide="${Number(slideNumber) || 0}" ${initiallyHidden ? "hidden" : ""}><select class="page-name-prefix-select" aria-label="页面类型">${options}</select><select class="page-name-suffix-select" aria-label="已有细节类型" ${suffixHidden ? "hidden disabled" : ""}>${suffixOptions}</select><div class="page-name-create-row"><input class="page-name-suffix-input" name="page-name-suffix" type="text" value="${escapeHtml(parts.suffix)}" placeholder="新建或编辑细节类型…" aria-label="新建或编辑细节类型" autocomplete="off" ${suffixHidden ? "hidden disabled" : ""}><button class="save-page-name" type="button">保存分类</button></div></div>`;
}

function pageNameControlsHtml(project, slide, prefixes = pageNamePrefixes(), memory = pageClassificationMemory()) {
  const status = pageNameStatus(slide);
  const label = slide?.classification?.label || "待确认";
  const statusClass = status === "已保存" ? "is-confirmed" : "is-pending";
  const saved = status === "已保存";
  if (!saved && slide?.pending_group_id) {
    const pendingLabel = slide?.classification_candidate?.label || label;
    return `<div class="page-name-summary"><div class="classification-pill is-pending">${escapeHtml(pendingLabel)} <span>分组待确认</span></div></div>`;
  }
  const editorId = `page-name-editor-${String(project?.id || "project").replace(/[^a-zA-Z0-9_-]/g, "-")}-${Number(slide?.number) || 0}`;
  const editButton = saved ? `<button class="edit-slide-classification" type="button" aria-expanded="false" aria-controls="${escapeHtml(editorId)}">编辑分类</button>` : "";
  return `<div class="page-name-summary"><div class="classification-pill ${statusClass}">${escapeHtml(label)} <span>${status}</span></div>${editButton}</div>${pageNameEditorHtml(slide, prefixes, memory, project?.id || "", slide?.number || 0, saved)}`;
}

function pageNumberRangeLabel(values) {
  const numbers = [...new Set((Array.isArray(values) ? values : []).map(Number).filter((value) => Number.isInteger(value) && value > 0))].sort((left, right) => left - right);
  if (!numbers.length) return "页码待确认";
  const ranges = [];
  let start = numbers[0];
  let end = numbers[0];
  for (const number of numbers.slice(1)) {
    if (number === end + 1) {
      end = number;
      continue;
    }
    ranges.push(start === end ? `${start}` : `${start}-${end}`);
    start = number;
    end = number;
  }
  ranges.push(start === end ? `${start}` : `${start}-${end}`);
  return `第 ${ranges.join("、")} 页`;
}

function pageNameRecognitionStatusText(recognition) {
  const groups = Array.isArray(recognition?.groups) ? recognition.groups : [];
  const pendingPages = new Set();
  groups.forEach((group) => (group?.slide_numbers || []).forEach((number) => {
    const normalized = Number(number);
    if (Number.isInteger(normalized) && normalized > 0) pendingPages.add(normalized);
  }));
  if (groups.length || pendingPages.size) return `已分组 ${groups.length} 组，${pendingPages.size} 页待确认`;
  return "当前没有待确认页面";
}

function pageNameGroupEditorHtml(group, prefixes = pageNamePrefixes(), memory = pageClassificationMemory(), projectId = "", batchId = "") {
  const candidateLabel = String(group?.candidate_label || "").trim();
  const parts = splitPageName(candidateLabel, prefixes);
  const selectedPrefix = prefixes.find((item) => String(item.id) === parts.prefixId);
  const fixed = Boolean(selectedPrefix?.allow_without_suffix);
  const roleLabels = {
    cover: "封面", story: "故事线", plan: "平面分析", render: "空间效果",
    collage: "软装拼贴", accessory: "饰品分析", brand: "品牌分析", back: "结尾",
  };
  const chapterLabels = { cover: "封面", story: "故事", plan: "平面", spaces: "空间", back: "结尾" };
  const recognizedType = selectedPrefix?.name || roleLabels[String(group?.role || "")] || "待确认";
  const space = String(group?.space || "").trim() || "待确认";
  const chapter = chapterLabels[String(group?.chapter || "")] || "待确认";
  const options = `<option value="" ${parts.prefixId ? "" : "selected"}>选择页面类型</option>${prefixes.map((item) => `<option value="${escapeHtml(item.id)}" ${String(item.id) === parts.prefixId ? "selected" : ""}>${escapeHtml(item.name)}</option>`).join("")}`;
  const suffixOptions = pageNameSuffixOptionsHtml(parts.prefixId, parts.suffix, prefixes, memory);
  return `<div class="page-name-group-content"><div class="page-name-group-facts"><div><span>页面类型</span><strong>${escapeHtml(recognizedType)}</strong></div><div><span>空间</span><strong>${escapeHtml(space)}</strong></div><div><span>候选完整名称</span><strong>${escapeHtml(candidateLabel || "待确认")}</strong></div><div><span>章节</span><strong>${escapeHtml(chapter)}</strong></div></div><div class="page-name-group-editor ${fixed ? "is-fixed" : ""}" data-page-name-group-editor data-project="${escapeHtml(projectId)}" data-group="${escapeHtml(group?.group_id || "")}" data-batch="${escapeHtml(batchId)}"><label><span>页面类型</span><select class="page-name-group-prefix-select" name="page-name-group-type" aria-label="页面类型">${options}</select></label><label class="page-name-group-existing-detail" ${fixed ? "hidden" : ""}><span>已有细节类型</span><select class="page-name-group-suffix-select" name="page-name-group-existing-detail" aria-label="已有细节类型" ${fixed ? "disabled" : ""}>${suffixOptions}</select></label><label class="page-name-group-new-detail" ${fixed ? "hidden" : ""}><span>新建或编辑细节类型</span><input class="page-name-group-suffix-input" name="page-name-group-detail" type="text" value="${escapeHtml(parts.suffix)}" placeholder="新建或编辑细节类型…" aria-label="新建或编辑细节类型" autocomplete="off" ${fixed ? "disabled" : ""}></label><div class="page-name-group-action"><button class="save-page-name-group" type="button">保存整组</button><p class="page-name-group-error" role="alert" hidden></p></div></div></div>`;
}

function pageNameGroupsHtml(project, prefixes = pageNamePrefixes(), memory = pageClassificationMemory()) {
  const recognition = project?.page_name_recognition || {};
  const groups = Array.isArray(recognition.groups) ? recognition.groups.filter((group) => Array.isArray(group?.slide_numbers) && group.slide_numbers.length) : [];
  if (!groups.length) return "";
  const pendingPages = new Set(groups.flatMap((group) => group.slide_numbers.map(Number).filter((number) => Number.isInteger(number) && number > 0)));
  const slides = new Map((project.slides || []).map((slide) => [Number(slide.number), slide]));
  const cards = groups.map((group) => {
    const representativeNumber = Number(group.representative_slide_number || group.slide_numbers[0]);
    const representative = slides.get(representativeNumber);
    const memberCount = new Set(group.slide_numbers.map(Number)).size;
    const preview = representative?.preview_url
      ? `<img src="${escapeHtml(representative.preview_url)}" alt="第 ${representativeNumber} 页代表页预览" width="480" height="270" loading="lazy">`
      : `<span>第 ${representativeNumber || "?"} 页</span>`;
    return `<article class="page-name-group-card" data-page-name-group="${escapeHtml(group.group_id || "")}"><button class="page-name-group-preview" type="button" data-slide-preview data-project="${escapeHtml(project.id || "")}" data-slide="${representativeNumber}" aria-label="查看第 ${representativeNumber} 页代表页">${preview}</button><div class="page-name-group-body"><div class="page-name-group-heading"><div><span>${escapeHtml(pageNumberRangeLabel(group.slide_numbers))}</span><strong>${memberCount} 个页面</strong></div><span class="page-name-group-badge">待确认</span></div>${pageNameGroupEditorHtml(group, prefixes, memory, project.id || "", recognition.batch_id || "")}</div></article>`;
  }).join("");
  return `<section id="pageNameGroups" class="page-name-groups" tabindex="-1" aria-labelledby="pageNameGroupsTitle"><div class="page-name-groups-summary" role="status" aria-live="polite" aria-atomic="true"><div><span class="section-kicker">页面识别</span><h3 id="pageNameGroupsTitle">待确认页面分组</h3><p>确认一次即可保存整组页面，已人工保存的页面不会出现在这里。</p></div><div class="page-name-groups-count"><strong>${groups.length} 组</strong><span>${pendingPages.size} 页待确认</span></div></div><div class="page-name-group-list">${cards}</div></section>`;
}

function togglePageNameEditor(button) {
  const card = button.closest("[data-slide-card]");
  const editor = card?.querySelector("[data-page-name-editor]");
  if (!editor) return;
  editor.hidden = !editor.hidden;
  button.setAttribute("aria-expanded", String(!editor.hidden));
  if (!editor.hidden) editor.querySelector(".page-name-prefix-select")?.focus();
}

function pagePrefixManagerHtml(prefixes = pageNamePrefixes()) {
  const rows = prefixes.map((item) => `<div class="page-prefix-row"><input class="page-prefix-name-input" data-prefix="${escapeHtml(item.id)}" type="text" value="${escapeHtml(item.name)}" aria-label="修改页面类型：${escapeHtml(item.name)}"><span>${item.allow_without_suffix ? "固定名称" : "组合名称"}</span><button class="save-page-prefix-rename" data-prefix="${escapeHtml(item.id)}" type="button">保存修改</button></div>`).join("");
  return `<div id="pagePrefixModal" class="taxonomy-modal page-prefix-modal" role="dialog" aria-modal="true" aria-labelledby="pagePrefixTitle" tabindex="-1"><div class="taxonomy-dialog page-prefix-dialog"><div class="taxonomy-dialog-head"><div><span class="section-kicker">分页命名</span><h3 id="pagePrefixTitle">管理页面类型</h3></div><button id="pagePrefixClose" class="ghost-button icon-button" type="button" aria-label="关闭">×</button></div><p class="taxonomy-note">系统只能使用这里已有的页面类型。新增页面类型由你决定；修改名称会同步更新已有页面、系统预填和长期记忆。</p><div class="taxonomy-add-row"><input id="newPageNamePrefix" class="small-input" type="text" placeholder="新增页面类型…"><button id="addPageNamePrefix" class="ghost-button" type="button">新增页面类型</button></div><div class="page-prefix-list">${rows}</div><p class="page-prefix-sync-note">保存修改后会同步更新已有页面，本期不提供删除页面类型。</p></div></div>`;
}

function formatDate(value) {
  if (!value) return "刚刚";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function setStatus(message, kind = "") {
  const target = $("#uploadStatus");
  target.setAttribute("role", "status");
  target.setAttribute("aria-live", "polite");
  // aria-live="polite" announces asynchronous saves without interrupting input.
  target.textContent = message;
  target.className = `upload-status ${kind}`;
}

function dialogFocusableElements(dialog) {
  if (!dialog) return [];
  return Array.from(dialog.querySelectorAll("button, [href], input, select, textarea, [tabindex]:not([tabindex=\"-1\"])"))
    .filter((element) => !element.disabled && !element.hidden && !element.closest("[hidden]"));
}

function activateDialogFocus(dialog, initialSelector = "") {
  if (!dialog) return;
  if (dialogState.element && dialogState.element !== dialog) deactivateDialogFocus(dialogState.element, false);
  deactivateDialogFocus(dialog, false);
  dialogState.element = dialog;
  dialogState.returnFocus = document.activeElement;
  if (!dialog.hasAttribute("tabindex")) dialog.setAttribute("tabindex", "-1");
  const handler = (event) => {
    if (event.key !== "Tab") return;
    const focusables = dialogFocusableElements(dialog);
    if (!focusables.length) {
      event.preventDefault();
      dialog.focus();
      return;
    }
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };
  dialog.addEventListener("keydown", handler);
  dialogState.handler = handler;
  const initial = initialSelector ? dialog.querySelector(initialSelector) : null;
  const focusable = initial && !initial.disabled ? initial : dialogFocusableElements(dialog)[0];
  (focusable || dialog).focus();
}

function deactivateDialogFocus(dialog, restoreFocus = true) {
  if (!dialog || dialogState.element !== dialog) return;
  if (dialogState.handler) dialog.removeEventListener("keydown", dialogState.handler);
  const returnFocus = dialogState.returnFocus;
  dialogState.element = null;
  dialogState.returnFocus = null;
  dialogState.handler = null;
  if (restoreFocus && returnFocus?.isConnected) returnFocus.focus();
}

function assetIsStored(asset) {
  const project = (state.library.projects || []).find((item) => item.id === asset.project_id);
  if (!project || !Boolean(project.assets_saved ?? projectStorageMode(project) === "assets")) return false;
  if (!Array.isArray(project.asset_page_numbers)) return true;
  const storedPages = new Set(project.asset_page_numbers.map(Number));
  return assetSourcePages(asset).some((page) => storedPages.has(page));
}

function isStyleReferenceAsset(asset) {
  return asset?.library_scope === "style" || asset?.category === "空间效果图";
}

function normalizeDisplayCategory(value) {
  const category = String(value || "").trim();
  return CATEGORIES.includes(category) ? category : "待确认";
}

function isReviewPending(asset) {
  return asset?.review_state === "pending" && asset?.recognition_draft && typeof asset.recognition_draft === "object";
}

function classificationView(asset) {
  const view = isReviewPending(asset) ? { ...asset, ...asset.recognition_draft, excluded: false } : { ...asset };
  const category = normalizeDisplayCategory(view.category);
  if (category !== view.category) {
    view.category = category;
    view.subcategory = "其他";
    view.object_type = "";
  }
  return view;
}

function pageTypeFamily(label) {
  const value = String(label || "").trim();
  if (value === "效果图页" || value.startsWith("效果图")) return "render";
  if (value.startsWith("故事线")) return "story";
  if (value.startsWith("软装方案拼贴")) return "collage";
  if (value.startsWith("饰品分析")) return "accessory";
  if (value.startsWith("家具品牌分析")) return "furniture-detail";
  if (value.startsWith("平面") || value.startsWith("户型")) return "plan";
  if (value.startsWith("封面") || value === "封底") return "cover";
  return "other";
}

function sourcePageTypeLabels(asset) {
  const project = (state.library.projects || []).find((item) => item.id === asset?.project_id);
  if (!project) return [];
  const slides = new Map((project.slides || []).map((slide) => [Number(slide.number), slide]));
  return assetSourcePages(asset).map((page) => String(slides.get(Number(page))?.classification?.label || "").trim()).filter((label, index, labels) => label && !["待确认", "其他/待确认"].includes(label) && labels.indexOf(label) === index);
}

function defaultAssetPageTypes(category, objectType = "", asset = null) {
  const sourceLabels = sourcePageTypeLabels(asset);
  if (sourceLabels.length) return PAGE_TYPES.filter(([, label]) => sourceLabels.includes(label)).map(([key]) => key);
  return [];
}

function assetPageTypes(asset) {
  const valid = new Set(PAGE_TYPES.map(([key]) => key));
  const stored = Array.isArray(asset?.page_types) ? asset.page_types.filter((key) => valid.has(key)) : [];
  return stored.length ? [...new Set(stored)] : defaultAssetPageTypes(asset?.category || "待确认", asset?.object_type || "", asset);
}

function assetMatchesPageType(asset, pageType) {
  return assetPageTypes(asset).includes(pageType);
}

function objectTypeOptions(category, selected = "") {
  const options = [...(OBJECT_TYPES[normalizeDisplayCategory(category)] || [])];
  if (selected && !options.includes(selected)) options.unshift(selected);
  return `<option value="">具体类型</option>${options.map((item) => `<option value="${escapeHtml(item)}" ${item === selected ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}`;
}

function assetPageTypeMenu(asset, inputClass) {
  const selected = new Set(assetPageTypes(asset));
  const source = new Set(defaultAssetPageTypes(asset?.category || "待确认", "", asset));
  return `<details class="asset-page-types"><summary>适用页面 · ${selected.size}</summary><div class="asset-page-type-list">${PAGE_TYPES.map(([key, label]) => `<label class="${source.has(key) ? "is-source-page" : ""}" title="${source.has(key) ? "原方案出现页" : "手动扩展页面"}"><input class="${inputClass}" data-asset="${asset.id}" type="checkbox" value="${key}" ${selected.has(key) ? "checked" : ""} ${asset.excluded ? "disabled" : ""}><span>${escapeHtml(label)}</span></label>`).join("")}</div></details>`;
}

function visibleAssets() {
  return (state.library.assets || []).filter((asset) => !asset.excluded && !isReviewPending(asset) && !isStyleReferenceAsset(asset) && assetIsStored(asset));
}

function updateStats() {
  const projects = state.library.projects || [];
  const assets = visibleAssets();
  const slides = projects.reduce((sum, project) => sum + (project.slide_count || 0), 0);
  const styles = new Set(projects.map((project) => project.style).filter(Boolean));
  const pendingPageNumbers = new Set();
  projects.forEach((project) => {
    const projectId = String(project.id || "");
    const groups = Array.isArray(project.page_name_recognition?.groups) ? project.page_name_recognition.groups : [];
    groups.forEach((group) => (group.slide_numbers || []).forEach((number) => {
      const normalized = Number(number);
      if (Number.isInteger(normalized) && normalized > 0) pendingPageNumbers.add(`${projectId}:${normalized}`);
    }));
  });
  $("#projectCount").textContent = projects.length;
  $("#assetCount").textContent = assets.length;
  $("#slideCount").textContent = slides;
  $("#styleCount").textContent = styles.size;
  $("#pendingPageCount").textContent = pendingPageNumbers.size;
  const pendingTask = $("#pendingPageTask");
  pendingTask.disabled = pendingPageNumbers.size === 0;
  pendingTask.setAttribute("aria-label", pendingPageNumbers.size ? `查看 ${pendingPageNumbers.size} 个待确认页面` : "当前没有待确认页面");
}

function recognitionLabel(project) {
  const recognition = project.recognition || {};
  if ((project.storage_mode || "assets") === "pending") return "待选择储存方式";
  const inventory = projectRecognitionInventory(project);
  if (inventory.reviewPending > 0) return `有 ${inventory.reviewPending} 张待保存分类`;
  if (inventory.pending > 0 && ["completed", "partial"].includes(recognition.status)) return `还有 ${inventory.pending} 张待确认`;
  if (recognition.status === "completed") return recognition.provider === "cloud" ? "云端识别完成" : "本地识别完成";
  if (recognition.status === "partial") return `还有 ${inventory.pending} 张待确认`;
  if (recognition.status === "paused") return "识别已暂停";
  if (recognition.status === "queued") return "识别任务排队中";
  if (recognition.status === "running") return "正在识别";
  if (recognition.status === "cancelled") return "识别已取消";
  if (recognition.status === "failed") return "识别失败";
  return "待选择识别方式";
}

function projectRecognitionInventory(project) {
  const selectedPages = new Set((project.asset_page_numbers || []).map(Number));
  const activePages = new Set((project.slides || []).filter((slide) => !slide.deleted).map((slide) => Number(slide.number)));
  const assets = (state.library.assets || []).filter((asset) => asset.project_id === project.id
    && !asset.excluded
    && !isStyleReferenceAsset(asset)
    && (!selectedPages.size || selectedPages.has(Number(asset.source_page)))
    && (!activePages.size || activePages.has(Number(asset.source_page))));
  const reviewPending = assets.filter((asset) => isReviewPending(asset)).length;
  const pending = assets.filter((asset) => asset.category === "待确认" && !isReviewPending(asset)).length;
  return { total: assets.length, pending, reviewPending, completed: assets.length - pending - reviewPending };
}

function activeRecognitionJob(projectId) {
  return (state.recognition.jobs || []).find((job) => job.project_id === projectId && ["queued", "running", "paused"].includes(job.status)) || null;
}

function renderProjects() {
  const target = $("#projectList");
  const projects = state.library.projects || [];
  if (!projects.length) {
    target.innerHTML = `<div class="empty-state"><div class="empty-icon">◇</div><h4>还没有储存方案</h4><p>从左侧选择一份 PPTX 或 PDF。</p></div>`;
    return;
  }
  target.innerHTML = projects.map((project) => {
    const preview = (project.slides || [])[0]?.preview_url;
    return `<article class="project-card" data-project="${project.id}" role="button" tabindex="0" aria-label="打开${escapeHtml(project.name)}">
      <div class="project-preview">${preview ? `<img src="${preview}" alt="方案预览">` : `<span>方案<br>预览</span>`}</div>
      <div class="project-card-body">
        <div class="project-card-top"><span class="style-pill">${escapeHtml(project.style || "未指定风格")}</span><span class="project-date">${formatDate(project.created_at)}</span></div>
        <h4 title="${escapeHtml(project.name)}">${escapeHtml(project.name)}</h4>
        <div class="project-meta"><span>${project.slide_count || 0} 个页面</span><span>${project.asset_count || 0} 张图片</span></div>
        <div class="recognition-state">${recognitionLabel(project)}</div>
      </div>
    </article>`;
  }).join("");
  $$(".project-card").forEach((card) => {
    const open = () => openProject(card.dataset.project);
    card.addEventListener("click", open);
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
  });
}

function cloudProviderOptions() {
  const providers = state.recognition.cloud?.providers || [];
  return providers.map((provider) => `<option value="${provider.id}" data-model="${escapeHtml(provider.model)}">${escapeHtml(provider.name)}</option>`).join("");
}

function projectStorageMode(project) {
  if (project?.storage_mode === "template") return "template";
  if (project?.storage_mode === "pending") return "pending";
  return "assets";
}

function projectSlideNumbers(project, key) {
  if (Array.isArray(project?.[key])) return new Set(project[key].map(Number).filter(Number.isFinite));
  return new Set((project?.slides || []).filter((slide) => !slide.deleted).map((slide) => Number(slide.number)));
}

function storageModeSectionHtml(project) {
  const mode = projectStorageMode(project);
  const templateSaved = Boolean(project?.template_saved || project?.template_learned);
  const assetsSaved = Boolean(project?.assets_saved ?? mode === "assets") && projectSlideNumbers(project, "asset_page_numbers").size > 0;
  const options = [
    ["template", "保存方案模板", "只学习排版，不改动图片资料", mode === "template", templateSaved],
    ["assets", "保存图片并分类", "保存全部未删除页面的图片并识别", mode === "assets", assetsSaved],
  ];
  return `<section class="storage-mode-section"><div class="storage-mode-heading"><div><span class="section-kicker">方案储存用途</span><h3>${templateSaved ? "方案模板已保存" : mode === "assets" ? "图片资料已保存" : "选择整套方案的储存用途"}</h3></div><span class="storage-mode-state">${templateSaved && assetsSaved ? "模板 + 图片" : templateSaved ? "排版模板" : assetsSaved ? "图片资料" : "待选择"}</span></div><div class="storage-mode-options">${options.map(([key, label, hint, active, saved]) => `<button class="storage-mode-option ${active ? "is-selected" : ""}" type="button" data-storage-mode="${key}"><strong>${label}</strong><span>${hint}</span>${saved ? "<em>已保存</em>" : ""}</button>`).join("")}</div><p class="storage-mode-note">储存操作默认处理全部未删除页面；模板不会删除或重分类现有图片。</p></section>`;
}

async function chooseStorageMode(mode) {
  const projectId = state.activeProjectId;
  const project = state.library.projects.find((item) => item.id === projectId);
  if (!project || !["template", "assets"].includes(mode)) return;
  const slideNumbers = (project.slides || [])
    .filter((slide) => !slide.deleted && Number.isFinite(Number(slide.number)))
    .map((slide) => Number(slide.number));
  if (!slideNumbers.length) {
    setStatus("没有可处理的方案页面", "error");
    return;
  }
  try {
    setStatus(mode === "template" ? "正在保存全部页面的模板排版" : "正在保存全部页面的图片", "");
    const response = await fetch(`/api/projects/${projectId}/storage-mode`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, slide_numbers: slideNumbers }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "方案储存方式切换失败");
    await loadLibrary(false);
    openProject(projectId);
    setStatus(mode === "template" ? "模板排版已保存，图片资料未改变" : "图片已保存，可开始分类", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function deleteProjectSlide(projectId, slideNumber) {
  if (!window.confirm(`删除第 ${slideNumber} 页后，页面会保留在原页码位置并可随时恢复，该页图片会移入已排除列表。是否继续？`)) return;
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}`, { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "删除页面失败");
    await loadLibrary(false);
    openProject(projectId);
    setStatus(`第 ${slideNumber} 页已标记删除，仍保留在原位置并可恢复`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function restoreProjectSlide(projectId, slideNumber) {
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ restore: true }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "恢复页面失败");
    await loadLibrary(false);
    openProject(projectId);
    setStatus(`第 ${slideNumber} 页已恢复到原位置；该页已排除图片保持不变`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function assetSourcePages(asset) {
  const pages = Array.isArray(asset?.source_pages) ? asset.source_pages : [asset?.source_page];
  return [...new Set(pages.map((page) => Number(page)).filter((page) => Number.isFinite(page) && page > 0))].sort((left, right) => left - right);
}

function assetSourcePageLabel(asset) {
  const pages = assetSourcePages(asset);
  return pages.length > 1 ? `第 ${pages.join("、")} 页` : `第 ${pages[0] || "?"} 页`;
}

function openAssetSourcePage(assetId, requestedPage = null) {
  const asset = state.library.assets.find((item) => item.id === assetId);
  const project = state.library.projects.find((item) => item.id === asset?.project_id);
  const sourcePages = assetSourcePages(asset);
  const slideNumber = Number(requestedPage || sourcePages[0] || asset?.source_page);
  const slide = project?.slides?.find((item) => Number(item.number) === slideNumber);
  if (!asset || !project || !slide || !Number.isFinite(slideNumber)) {
    setStatus("没有找到这张图片对应的原方案页面", "error");
    return;
  }
  openSlideEditor(project.id, slideNumber);
}

function openProject(projectId) {
  const project = state.library.projects.find((item) => item.id === projectId);
  if (!project) return;
  state.activeProjectId = projectId;
  document.body.classList.add("project-active");
  state.view = "overview";
  $("#viewTitle").textContent = project.name;
  $("#overviewView").classList.remove("hidden");
  $("#assetsView").classList.add("hidden");
  $("#stylesView").classList.add("hidden");
  $("#compositionView").classList.add("hidden");
  $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === "overview"));

  const local = state.recognition.local || {};
  const recognition = project.recognition || { status: "stored" };
  const inventory = projectRecognitionInventory(project);
  const completed = inventory.completed;
  const total = inventory.total;
  const currentJob = activeRecognitionJob(project.id);
  if (currentJob) state.activeJobId = currentJob.id;
  const batchCompleted = currentJob?.completed ?? recognition.batch_completed ?? 0;
  const batchTotal = currentJob?.total ?? recognition.batch_total ?? 0;
  const progressVisible = Boolean(currentJob);
  const progressAction = currentJob?.status === "paused"
    ? `<button id="resumeRecognition" class="ghost-button recognition-job-action" type="button">▶ 继续</button>`
    : `<button id="pauseRecognition" class="ghost-button recognition-job-action" type="button">Ⅱ 暂停</button>`;
  const cloudConfigured = state.recognition.cloud?.configured || {};
  const mode = projectStorageMode(project);
  const storedSlides = (project.slides || []).filter((slide) => !slide.deleted);
  const displaySlides = [...(project.slides || [])].sort((left, right) => Number(left.number) - Number(right.number));
  const deletedSlideCount = displaySlides.filter((slide) => slide.deleted).length;
  const pageNameRecognitionState = state.pageNameRecognition.projectId === projectId ? state.pageNameRecognition.status : "idle";
  const pendingPageNameGroups = Array.isArray(project.page_name_recognition?.groups) ? project.page_name_recognition.groups : [];
  const pageNameRecognitionLabel = pageNameRecognitionState === "running" ? "正在识别页面类型…" : pageNameRecognitionState === "failed" ? "识别失败，重试" : pendingPageNameGroups.length ? `待确认 ${pendingPageNameGroups.length} 组` : "识别页面类型";
  const pageNameRecognitionBusy = pageNameRecognitionState === "running";
  const templateRecognition = project.template_recognition || {};
  const templateRecognitionDone = templateRecognition.status === "completed";
  const recognitionSection = mode === "assets" ? `<section class="recognition-section">
      <div class="recognition-heading"><div><span class="section-kicker">图片识别</span><h3>${recognitionLabel(project)}</h3></div><div class="recognition-heading-actions"><span class="recognition-summary">已分类 ${completed}/${total} · 待确认 ${inventory.pending}${inventory.reviewPending ? ` · 待保存 ${inventory.reviewPending}` : ""}</span><button id="resetRecognition" class="ghost-button" type="button">重置分类</button></div></div>
      <div class="recognition-batch-controls">
        <label class="recognition-pending-toggle"><input id="pendingOnlyToggle" type="checkbox" ${state.recognitionPendingOnly ? "checked" : ""}><span>只识别待确认图片</span><strong>${inventory.pending} 张</strong></label>
        <div class="recognition-batch-size"><span>每批处理</span><div class="batch-size-segments" role="group" aria-label="每批识别数量">${[10, 20, 50].map((size) => `<button class="batch-size-button ${state.recognitionBatchSize === size ? "is-active" : ""}" data-batch-size="${size}" type="button" aria-pressed="${state.recognitionBatchSize === size}">${size} 张</button>`).join("")}</div></div>
      </div>
      <div id="recognitionProgress" class="recognition-progress ${progressVisible ? "" : "hidden"}" role="status" aria-live="polite" aria-atomic="true">
        <div class="progress-track"><span id="recognitionProgressBar" style="width:${batchTotal ? Math.round(batchCompleted / batchTotal * 100) : 0}%"></span></div>
        <div class="progress-meta"><span id="recognitionProgressText">本批 ${batchCompleted}/${batchTotal}</span>${progressAction}</div>
      </div>
      <div class="recognition-options">
        <article class="provider-card">
          <div class="provider-label">本地识别</div>
          <h4>${escapeHtml(local.model || "Qwen3-VL-4B-Instruct")}</h4>
          <div class="provider-meta"><span>4bit 安全模式</span><span>暂停或结束后释放显存</span></div>
          <button id="localRecognize" class="provider-button" type="button" ${local.available && !currentJob ? "" : "disabled"}>开始本地识别</button>
          <div class="provider-status">${escapeHtml(local.reason || (local.service_running ? "本地服务已就绪" : "K 盘模型已就绪"))}</div>
        </article>
        <article class="provider-card cloud-provider">
          <div class="provider-label">云端识别</div>
          <div class="cloud-fields">
            <select id="cloudProvider" class="small-select">${cloudProviderOptions()}</select>
            <input id="cloudModel" class="small-input" type="text" value="${escapeHtml((state.recognition.cloud?.providers || [])[0]?.model || "qwen-vl-plus")}" aria-label="云端模型">
            <input id="cloudApiKey" class="small-input" type="password" placeholder="API Key（仅用于本次任务）" autocomplete="off">
          </div>
          <button id="cloudRecognize" class="provider-button cloud" type="button" ${currentJob ? "disabled" : ""}>连接云端识别</button>
          <div id="cloudProviderStatus" class="provider-status">${cloudConfigured.dashscope ? "已读取本机阿里云密钥" : "可粘贴阿里云百炼或 OpenAI API Key"}</div>
        </article>
      </div>
    </section>` : mode === "template" ? `<section class="recognition-section template-recognition-section">
      <div class="recognition-heading"><div><span class="section-kicker">方案模板识别</span><h3>${templateRecognitionDone ? "模板已识别，可重新识别" : "识别整套方案排版"}</h3></div><span class="recognition-summary">${templateRecognitionDone ? `${templateRecognition.completed || storedSlides.length}/${templateRecognition.total || storedSlides.length}` : "待开始"}</span></div>
      <div class="template-recognition-card"><button id="templateRecognize" class="provider-button" type="button">${templateRecognitionDone ? "重新识别模板" : "开始识别"}</button><div class="provider-status">读取原始 PPTX 的页面结构、文字框、图片位置和字号；不会识别、删除或改动图片资料。</div></div>
    </section>` : `<section class="recognition-section storage-mode-placeholder"><div class="storage-mode-placeholder-title">请先选择方案储存用途</div><p>选择“保存方案模板”或“保存图片并分类”后，相关操作会出现在这里。</p></section>`;

  $("#projectList").innerHTML = `<div class="project-storage-page"><div class="detail-toolbar"><button id="backToProjects" class="ghost-button" type="button">← 返回方案储存</button><span>${escapeHtml(project.style || "未指定风格")} · ${project.slide_count || 0} 个页面 · ${project.asset_count || 0} 张可用图片</span></div>
    ${storageModeSectionHtml(project)}
    ${recognitionSection}
    <div class="stored-pages-heading"><div><span class="section-kicker">已储存页面</span><h3>原方案页面</h3></div><div class="stored-pages-heading-actions">${deletedSlideCount ? `<span class="deleted-page-summary">已删除 ${deletedSlideCount} 页，可在原位置恢复</span>` : ""}<button id="recognizePageNames" class="ghost-button" type="button" aria-busy="${pageNameRecognitionBusy ? "true" : "false"}" ${pageNameRecognitionBusy ? "disabled" : ""}>${pageNameRecognitionLabel}</button><button id="managePagePrefixes" class="ghost-button" type="button">管理页面类型</button></div></div>
    ${pageNameGroupsHtml(project)}
    <div class="slide-list">${displaySlides.map((slide) => `<article class="slide-card ${slide.deleted ? "is-deleted" : ""}" data-slide-card="${slide.number}" tabindex="-1">
      <div class="slide-preview ${slide.deleted ? "" : "is-clickable"}" ${slide.deleted ? "" : `data-slide-preview data-project="${project.id}" data-slide="${slide.number}" role="button" tabindex="0" aria-label="查看第 ${slide.number} 页与图片"`}>${slide.preview_url ? `<img src="${slide.preview_url}" alt="第 ${slide.number} 页预览">` : `<span>第 ${slide.number} 页</span>`}${slide.deleted ? `<span class="deleted-page-badge">已删除</span>` : ""}</div>
      <div class="slide-info"><div class="slide-number">第 ${slide.number} 页</div>${slide.deleted ? `<div class="classification-pill">${escapeHtml(slide.classification?.label || "待确认")} <span>${pageNameStatus(slide)}</span></div><div class="slide-deleted-note">页面仍保留原页码；恢复页面不会恢复已排除图片。</div>` : pageNameControlsHtml(project, slide)}<p>${escapeHtml(slide.text || "未提取到文字")}</p><div class="slide-meta">图片 ${slide.image_count || 0} 张</div><div class="slide-actions">${slide.deleted ? `<button class="restore-slide-page" data-project="${project.id}" data-slide="${slide.number}" type="button">恢复页面</button>` : `<button class="slide-recognize" data-project="${project.id}" data-slide="${slide.number}" type="button">补识别本页</button><button class="delete-slide-page" data-project="${project.id}" data-slide="${slide.number}" type="button">删除页面</button>`}</div></div>
    </article>`).join("")}</div></div>`;

  $("#backToProjects").addEventListener("click", () => switchView("overview"));
  $("#recognizePageNames").addEventListener("click", recognizeProjectPageNames);
  $("#managePagePrefixes").addEventListener("click", openPagePrefixManager);
  $$('[data-storage-mode]').forEach((button) => button.addEventListener("click", () => chooseStorageMode(button.dataset.storageMode)));
  $$('[data-slide-preview]').forEach((preview) => {
    const open = () => openSlideEditor(preview.dataset.project, Number(preview.dataset.slide));
    preview.addEventListener("click", open);
    preview.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      open();
    });
  });
  $$('[data-page-name-group-editor]').forEach((editor) => {
    const typeSelect = editor.querySelector('.page-name-group-prefix-select');
    const existingDetail = editor.querySelector('.page-name-group-suffix-select');
    const detailInput = editor.querySelector('.page-name-group-suffix-input');
    const saveButton = editor.querySelector('.save-page-name-group');
    typeSelect.addEventListener('change', () => updatePageNameGroupEditorFields(editor, true));
    existingDetail.addEventListener('change', () => {
      if (existingDetail.value) detailInput.value = existingDetail.value;
    });
    saveButton.addEventListener('click', () => savePageNameGroup(editor, saveButton));
    detailInput.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') savePageNameGroup(editor, saveButton);
    });
    updatePageNameGroupEditorFields(editor);
  });
  $$(".slide-recognize").forEach((button) => button.addEventListener("click", () => startSlideRecognition(button.dataset.project, Number(button.dataset.slide), button)));
  $$(".delete-slide-page").forEach((button) => button.addEventListener("click", () => deleteProjectSlide(button.dataset.project, Number(button.dataset.slide))));
  $$(".restore-slide-page").forEach((button) => button.addEventListener("click", () => restoreProjectSlide(button.dataset.project, Number(button.dataset.slide))));
  $$(".edit-slide-classification").forEach((button) => button.addEventListener("click", () => togglePageNameEditor(button)));
  $$("[data-page-name-editor]").forEach((editor) => {
    const prefix = editor.querySelector(".page-name-prefix-select");
    const existingSuffix = editor.querySelector(".page-name-suffix-select");
    const suffix = editor.querySelector(".page-name-suffix-input");
    const save = editor.querySelector(".save-page-name");
    prefix.addEventListener("change", () => updatePageNameEditorFields(editor, true));
    existingSuffix.addEventListener("change", () => {
      if (existingSuffix.value) suffix.value = existingSuffix.value;
    });
    save.addEventListener("click", () => saveSlidePageName(editor, save));
    suffix.addEventListener("keydown", (event) => {
      if (event.key === "Enter") saveSlidePageName(editor, save);
    });
    updatePageNameEditorFields(editor);
  });
  if ($("#templateRecognize")) $("#templateRecognize").addEventListener("click", startTemplateRecognition);
  if ($("#localRecognize")) $("#localRecognize").addEventListener("click", () => startRecognition("local"));
  if ($("#cloudRecognize")) $("#cloudRecognize").addEventListener("click", () => startRecognition("cloud"));
  if ($("#pendingOnlyToggle")) $("#pendingOnlyToggle").addEventListener("change", (event) => {
    state.recognitionPendingOnly = event.target.checked;
  });
  $$(".batch-size-button").forEach((button) => button.addEventListener("click", () => {
    state.recognitionBatchSize = Number(button.dataset.batchSize) || 10;
    $$(".batch-size-button").forEach((item) => {
      const selected = item === button;
      item.classList.toggle("is-active", selected);
      item.setAttribute("aria-pressed", String(selected));
    });
  }));
  if ($("#cloudProvider")) $("#cloudProvider").addEventListener("change", (event) => {
    const selected = event.target.selectedOptions[0];
    $("#cloudModel").value = selected?.dataset.model || "";
    const configured = state.recognition.cloud?.configured?.[event.target.value];
    $("#cloudProviderStatus").textContent = configured ? "已读取本机密钥" : "需要填写本次任务使用的 API Key";
  });
  if ($("#pauseRecognition")) $("#pauseRecognition").addEventListener("click", pauseRecognition);
  if ($("#resumeRecognition")) $("#resumeRecognition").addEventListener("click", resumeRecognition);
  if ($("#resetRecognition")) $("#resetRecognition").addEventListener("click", resetRecognition);
  if (currentJob && currentJob.status !== "paused") pollRecognition(currentJob.id, projectId);
}

async function startTemplateRecognition() {
  const projectId = state.activeProjectId;
  const button = $("#templateRecognize");
  if (!projectId || !button) return;
  button.disabled = true;
  setStatus("正在读取原始方案的排版结构", "");
  try {
    const response = await fetch(`/api/projects/${projectId}/template-recognition`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "方案模板识别失败");
    await loadLibrary(false);
    const projectIndex = state.library.projects.findIndex((item) => item.id === projectId);
    if (projectIndex >= 0 && data.project) state.library.projects[projectIndex] = data.project;
    const project = state.library.projects.find((item) => item.id === projectId);
    if (project && data.template_recognition) project.template_recognition = data.template_recognition;
    openProject(projectId);
    setStatus(`模板识别完成，已保存 ${data.template_recognition?.completed || 0} 个页面的排版结构`, "success");
  } catch (error) {
    setStatus(error.message, "error");
    button.disabled = false;
  }
}

async function recognizeProjectPageNames() {
  const projectId = state.activeProjectId;
  const button = $("#recognizePageNames");
  if (!projectId || !button || (state.pageNameRecognition.projectId === projectId && state.pageNameRecognition.status === "running")) return;
  state.pageNameRecognition = { projectId, status: "running", error: "", result: null };
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.textContent = "正在识别页面类型…";
  setStatus("正在识别页面类型", "");
  try {
    const response = await fetch(`/api/projects/${projectId}/page-name-recognition`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "页面类型识别失败");
    await loadLibrary(false);
    state.pageNameRecognition = { projectId, status: "completed", error: "", result: data.result || null };
    openProject(projectId);
    const result = data.result || {};
    const summary = pageNameRecognitionStatusText(result);
    setStatus(summary, Array.isArray(result.groups) && result.groups.length ? "" : "success");
  } catch (error) {
    state.pageNameRecognition = { projectId, status: "failed", error: error.message, result: null };
    button.disabled = false;
    button.setAttribute("aria-busy", "false");
    button.textContent = "识别失败，重试";
    setStatus(error.message, "error");
  }
}

function updatePageNameEditorFields(editor, clearSuffix = false) {
  const prefixSelect = editor.querySelector(".page-name-prefix-select");
  const suffixSelect = editor.querySelector(".page-name-suffix-select");
  const suffixInput = editor.querySelector(".page-name-suffix-input");
  const prefix = pageNamePrefixes().find((item) => String(item.id) === String(prefixSelect.value));
  const fixed = Boolean(prefix?.allow_without_suffix);
  editor.classList.toggle("is-fixed", fixed);
  suffixSelect.hidden = fixed;
  suffixSelect.disabled = fixed || !prefix;
  suffixInput.hidden = fixed;
  suffixInput.disabled = fixed || !prefix;
  if (fixed) {
    suffixSelect.innerHTML = `<option value="">固定名称无需细节类型</option>`;
    suffixInput.value = "";
    return;
  }
  if (clearSuffix) suffixInput.value = "";
  suffixSelect.innerHTML = pageNameSuffixOptionsHtml(prefixSelect.value, suffixInput.value);
}

function updatePageNameGroupEditorFields(editor, clearSuffix = false) {
  const typeSelect = editor.querySelector('.page-name-group-prefix-select');
  const existingDetailRow = editor.querySelector('.page-name-group-existing-detail');
  const existingDetail = editor.querySelector('.page-name-group-suffix-select');
  const newDetailRow = editor.querySelector('.page-name-group-new-detail');
  const detailInput = editor.querySelector('.page-name-group-suffix-input');
  const selectedType = pageNamePrefixes().find((item) => String(item.id) === String(typeSelect.value));
  const fixed = Boolean(selectedType?.allow_without_suffix);
  editor.classList.toggle('is-fixed', fixed);
  existingDetailRow.hidden = fixed;
  existingDetail.disabled = fixed || !selectedType;
  newDetailRow.hidden = fixed;
  detailInput.disabled = fixed || !selectedType;
  if (fixed) {
    existingDetail.innerHTML = '<option value="">固定名称无需细节类型</option>';
    detailInput.value = '';
    return;
  }
  if (clearSuffix) detailInput.value = '';
  existingDetail.innerHTML = pageNameSuffixOptionsHtml(typeSelect.value, detailInput.value);
}

async function savePageNameGroup(editor, button) {
  const projectId = editor.dataset.project;
  const groupId = editor.dataset.group;
  const batchId = editor.dataset.batch;
  const typeSelect = editor.querySelector('.page-name-group-prefix-select');
  const detailInput = editor.querySelector('.page-name-group-suffix-input');
  const inlineError = editor.querySelector('.page-name-group-error');
  let pageName;
  try {
    pageName = buildPageNamePayload(typeSelect.value, detailInput.value);
  } catch (error) {
    inlineError.textContent = error.message;
    inlineError.hidden = false;
    setStatus(error.message, 'error');
    (typeSelect.value ? detailInput : typeSelect).focus();
    return;
  }
  inlineError.hidden = true;
  inlineError.textContent = '';
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  button.textContent = '正在保存…';
  try {
    const response = await fetch(`/api/projects/${projectId}/page-name-groups/${encodeURIComponent(groupId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expected_batch_id: batchId, ...pageName }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || (response.status === 409 ? '页面识别结果已变化，请重新识别' : '页面分组保存失败，请检查分类后重试'));
    if (data.project) {
      const projectIndex = state.library.projects.findIndex((item) => item.id === projectId);
      if (projectIndex >= 0) state.library.projects[projectIndex] = data.project;
    }
    await loadLibrary(false).catch(() => {});
    openProject(projectId);
    const skippedCount = data.result?.skipped_slide_numbers?.length || 0;
    if (skippedCount) setStatus(`${skippedCount}个页面状态已变化，请在刷新后的待确认分组中重新确认`, 'error');
    else setStatus(`已保存${data.result?.saved_slide_numbers?.length || 0}个页面的整组分类`, 'success');
  } catch (error) {
    inlineError.textContent = error.message;
    inlineError.hidden = false;
    setStatus(error.message, 'error');
    button.disabled = false;
    button.setAttribute('aria-busy', 'false');
    button.textContent = '保存整组';
  }
}

function openPendingPageGroups() {
  const projects = state.library.projects || [];
  const activeProject = projects.find((project) => project.id === state.activeProjectId && project.page_name_recognition?.groups?.length);
  const project = activeProject || projects.find((item) => item.page_name_recognition?.groups?.length);
  if (!project) return;
  openProject(project.id);
  requestAnimationFrame(() => {
    const groups = $('#pageNameGroups');
    groups?.scrollIntoView({ block: 'start', behavior: 'auto' });
    groups?.focus({ preventScroll: true });
  });
}

async function patchSlidePageName(projectId, slideNumber, body, button, successMessage) {
  button.disabled = true;
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "页面名称保存失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide && data.slide) Object.assign(slide, data.slide);
    try {
      await loadLibrary(false);
    } catch (_) {
      // The classification is already saved; keep the local response if a background refresh fails.
    }
    openProject(projectId);
    setStatus(successMessage || `第 ${slideNumber} 页名称已保存`, "success");
  } catch (error) {
    setStatus(error.message, "error");
    button.disabled = false;
  }
}

async function saveSlidePageName(editor, button) {
  const projectId = editor.dataset.project;
  const slideNumber = Number(editor.dataset.slide);
  const prefixId = editor.querySelector(".page-name-prefix-select").value;
  const suffix = editor.querySelector(".page-name-suffix-input").value;
  let pageName;
  try {
    pageName = buildPageNamePayload(prefixId, suffix);
  } catch (error) {
    setStatus(error.message, "error");
    return;
  }
  await patchSlidePageName(projectId, slideNumber, { classification: pageName }, button, `第 ${slideNumber} 页分类已保存`);
}

function closePagePrefixManager(restoreFocus = true) {
  const modal = $("#pagePrefixModal");
  deactivateDialogFocus(modal, restoreFocus);
  if (modal) modal.remove();
  pagePrefixReturnFocus = null;
}

function openPagePrefixManager() {
  closePagePrefixManager(false);
  pagePrefixReturnFocus = $("#managePagePrefixes") || document.activeElement;
  document.body.insertAdjacentHTML("beforeend", pagePrefixManagerHtml());
  const modal = $("#pagePrefixModal");
  $("#pagePrefixClose").addEventListener("click", () => closePagePrefixManager());
  modal.addEventListener("click", (event) => {
    if (event.target === modal) closePagePrefixManager();
  });
  modal.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closePagePrefixManager();
  });
  $("#addPageNamePrefix").addEventListener("click", (event) => createPageNamePrefix($("#newPageNamePrefix"), event.currentTarget));
  $("#newPageNamePrefix").addEventListener("keydown", (event) => {
    if (event.key === "Enter") createPageNamePrefix(event.currentTarget, $("#addPageNamePrefix"));
  });
  $$(".save-page-prefix-rename", modal).forEach((button) => button.addEventListener("click", () => renamePageNamePrefix(button)));
  activateDialogFocus(modal, "#newPageNamePrefix");
}

async function mutatePageNamePrefix(method, url, name, button, successMessage) {
  const normalizedName = String(name || "").trim();
  if (!normalizedName) {
    setStatus("请填写页面类型名称", "error");
    return;
  }
  button.disabled = true;
  try {
    const response = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: normalizedName }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "页面类型保存失败");
    state.library.page_name_prefixes = data.page_name_prefixes || [];
    closePagePrefixManager(false);
    if (state.activeProjectId) openProject(state.activeProjectId);
    openPagePrefixManager();
    setStatus(successMessage, "success");
    loadLibrary(false).catch(() => {});
  } catch (error) {
    setStatus(error.message, "error");
    button.disabled = false;
  }
}

async function createPageNamePrefix(input, button) {
  await mutatePageNamePrefix("POST", "/api/page-name-prefixes", input.value, button, `已新增页面类型“${String(input.value || "").trim()}”`);
}

async function renamePageNamePrefix(button) {
  const input = button.parentElement.querySelector(".page-prefix-name-input");
  const name = String(input.value || "").trim();
  if (name === input.defaultValue) return;
  if (!window.confirm(`修改页面类型后会同步更新已有页面、系统预填和长期记忆，确认改为“${name}”吗？`)) return;
  await mutatePageNamePrefix("PATCH", `/api/page-name-prefixes/${encodeURIComponent(button.dataset.prefix)}`, name, button, `页面类型已同步改为“${name}”`);
}

function pageTypeOptions(selected) {
  return PAGE_TYPES.map(([key, label]) => `<option value="${key}" ${selected === key ? "selected" : ""}>${escapeHtml(label)}</option>`).join("");
}

function slideAssets(projectId, slideNumber) {
  return (state.library.assets || [])
    .filter((asset) => asset.project_id === projectId && assetSourcePages(asset).includes(Number(slideNumber)))
    .sort((left, right) => Number(Boolean(left.excluded)) - Number(Boolean(right.excluded)));
}

async function startSlideRecognition(projectId, slideNumber, button) {
  if (!window.confirm(`只重新识别第 ${slideNumber} 页的图片，是否开始？`)) return;
  button.disabled = true;
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}/recognize/local`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "无法启动本页识别");
    state.activeJobId = data.job_id;
    setRecognitionProgress({ total: data.total || 0, completed: 0, excluded: 0, errors: 0 });
    pollRecognition(data.job_id, projectId);
  } catch (error) {
    button.disabled = false;
    setStatus(error.message, "error");
  }
}

async function saveSlideClassification(projectId, slideNumber, select) {
  const selected = PAGE_TYPES.find(([key]) => key === select.value) || PAGE_TYPES[PAGE_TYPES.length - 1];
  try {
    select.disabled = true;
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ classification: { key: selected[0], label: selected[1] } }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "页面分类保存失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide) slide.classification = data.slide.classification;
    setStatus("页面分类已保存", "success");
    openSlideEditor(projectId, slideNumber);
  } catch (error) {
    setStatus(error.message, "error");
    select.disabled = false;
  }
}

async function saveSlideAsset(assetId, updates, projectId, slideNumber) {
  try {
    const response = await fetch(`/api/assets/${assetId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(updates),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "图片保存失败");
    const asset = state.library.assets.find((item) => item.id === assetId);
    if (asset) Object.assign(asset, data.asset || updates);
    rebuildCompositionAssetIndex();
    setStatus(updates.excluded ? "图片已移入已排除，可恢复" : isStyleReferenceAsset(data.asset) ? "空间效果图已归入风格档案" : "图片分类已保存", "success");
    openSlideEditor(projectId, slideNumber);
  } catch (error) {
    setStatus(error.message, "error");
  }
}

/* Duplicate helper block retained below until the newer split-aware implementation.
function slideManualRegions(slide) {
  return Array.isArray(slide?.manual_regions) ? slide.manual_regions.filter((region) => region && region.id) : [];
}

async function createSlideRegion(projectId, slideNumber, region) {
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}/regions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(region),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "保存标记区域失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide && data.slide) Object.assign(slide, data.slide);
    if (data.asset) state.library.assets = [data.asset, ...(state.library.assets || []).filter((asset) => asset.id !== data.asset.id)];
    rebuildCompositionAssetIndex();
    openSlideEditor(projectId, slideNumber);
    setStatus("已把标记区域加入本页，重新识别时会优先处理", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function deleteSlideRegion(projectId, slideNumber, regionId) {
  if (!window.confirm("删除这个大图标记区域及对应候选图片？")) return;
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}/regions/${regionId}`, { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "删除标记区域失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide && data.slide) Object.assign(slide, data.slide);
    state.library.assets = (state.library.assets || []).filter((asset) => asset.id !== data.asset_id);
    rebuildCompositionAssetIndex();
    openSlideEditor(projectId, slideNumber);
    setStatus("已删除大图标记区域", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function setupSlideRegionMarker(projectId, slideNumber, slide) {
  const wrapper = $("#slideRegionCanvas");
  const previewButton = $("#slidePreviewButton");
  const layer = $("#slideRegionLayer");
  const image = previewButton?.querySelector("img");
  const toggle = $("#slideRegionToggle");
  if (!wrapper || !previewButton || !layer || !image || !toggle) return;
  let marking = false;
  let draft = null;

  const renderRegionBoxes = () => {
    layer.querySelectorAll(".slide-region-box:not(.is-draft)").forEach((box) => box.remove());
    slideManualRegions(slide).forEach((region, index) => {
      const box = document.createElement("div");
      box.className = "slide-region-box";
      box.style.left = `${Number(region.x || 0) * 100}%`;
      box.style.top = `${Number(region.y || 0) * 100}%`;
      box.style.width = `${Number(region.width || 0) * 100}%`;
      box.style.height = `${Number(region.height || 0) * 100}%`;
      box.innerHTML = `<span>${index + 1}</span><button type="button" data-slide-region-delete="${escapeHtml(region.id)}" aria-label="删除这个标记区域" title="删除这个标记区域">×</button>`;
      layer.appendChild(box);
    });
  };
  const syncLayer = () => {
    const wrapperRect = wrapper.getBoundingClientRect();
    const imageRect = image.getBoundingClientRect();
    if (!imageRect.width || !imageRect.height) return;
    layer.style.left = `${Math.max(0, imageRect.left - wrapperRect.left)}px`;
    layer.style.top = `${Math.max(0, imageRect.top - wrapperRect.top)}px`;
    layer.style.width = `${imageRect.width}px`;
    layer.style.height = `${imageRect.height}px`;
    renderRegionBoxes();
  };
  const setMarking = (value) => {
    marking = value;
    layer.classList.toggle("is-active", marking);
    toggle.classList.toggle("is-active", marking);
    toggle.textContent = marking ? "完成标记" : "标记大图区域";
    toggle.setAttribute("aria-pressed", String(marking));
    previewButton.classList.toggle("is-marking", marking);
  };
  const point = (event) => {
    const rect = image.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height)),
    };
  };
  const renderDraft = (current) => {
    let draftBox = $("#slideRegionDraft");
    if (!draftBox) {
      draftBox = document.createElement("div");
      draftBox.id = "slideRegionDraft";
      draftBox.className = "slide-region-box is-draft";
      layer.appendChild(draftBox);
    }
    draftBox.style.left = `${Math.min(draft.x, current.x) * 100}%`;
    draftBox.style.top = `${Math.min(draft.y, current.y) * 100}%`;
    draftBox.style.width = `${Math.abs(current.x - draft.x) * 100}%`;
    draftBox.style.height = `${Math.abs(current.y - draft.y) * 100}%`;
  };
  const finishDraft = (event) => {
    if (!draft) return;
    const current = point(event);
    const region = { x: Math.min(draft.x, current.x), y: Math.min(draft.y, current.y), width: Math.abs(current.x - draft.x), height: Math.abs(current.y - draft.y) };
    draft = null;
    $("#slideRegionDraft")?.remove();
    if (region.width < 0.01 || region.height < 0.01) {
      setStatus("请拖出一个完整的图片区域", "error");
      return;
    }
    setMarking(false);
    createSlideRegion(projectId, slideNumber, region);
  };
  toggle.addEventListener("click", () => setMarking(!marking));
  previewButton.addEventListener("click", () => {
    if (!marking) openImageViewer({ url: slide.preview_url, category: "页面预览", source_page: slide.number });
  });
  layer.addEventListener("pointerdown", (event) => {
    if (!marking || event.target.closest("[data-slide-region-delete]")) return;
    event.preventDefault();
    draft = point(event);
    layer.setPointerCapture?.(event.pointerId);
    renderDraft(draft);
  });
  layer.addEventListener("pointermove", (event) => {
    if (marking && draft) {
      event.preventDefault();
      renderDraft(point(event));
    }
  });
  layer.addEventListener("pointerup", (event) => { if (marking && draft) finishDraft(event); });
  layer.addEventListener("pointercancel", () => { draft = null; $("#slideRegionDraft")?.remove(); });
  layer.addEventListener("click", (event) => {
    const button = event.target.closest("[data-slide-region-delete]");
    if (!button) return;
    event.preventDefault();
    event.stopPropagation();
    deleteSlideRegion(projectId, slideNumber, button.dataset.slideRegionDelete);
  });
  image.addEventListener("load", syncLayer);
  window.addEventListener("resize", syncLayer);
  syncLayer();
}
*/

function slideManualRegions(slide) {
  return Array.isArray(slide?.manual_regions) ? slide.manual_regions.filter((region) => region && region.id) : [];
}

async function createSlideRegion(projectId, slideNumber, region) {
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}/regions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(region),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "保存标记区域失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide && data.slide) Object.assign(slide, data.slide);
    if (data.asset) state.library.assets = [data.asset, ...(state.library.assets || []).filter((asset) => asset.id !== data.asset.id)];
    openSlideEditor(projectId, slideNumber);
    setStatus("已把标记区域加入本页，重新识别时会优先处理", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function deleteSlideRegion(projectId, slideNumber, regionId) {
  if (!window.confirm("删除这个大图标记区域及对应候选图片？")) return;
  try {
    const response = await fetch(`/api/projects/${projectId}/slides/${slideNumber}/regions/${regionId}`, { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "删除标记区域失败");
    const project = state.library.projects.find((item) => item.id === projectId);
    const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
    if (slide && data.slide) Object.assign(slide, data.slide);
    state.library.assets = (state.library.assets || []).filter((asset) => asset.id !== data.asset_id);
    openSlideEditor(projectId, slideNumber);
    setStatus("已删除大图标记区域", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function splitSlideAsset(assetId, projectId, slideNumber) {
  if (!window.confirm("尝试把这张组合图片拆成多张独立 PNG？原图会保留。")) return;
  try {
    const response = await fetch(`/api/assets/${assetId}/split`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "拆散组合图片失败");
    const incoming = data.assets || [];
    const incomingIds = new Set(incoming.map((asset) => asset.id));
    state.library.assets = [...incoming, ...(state.library.assets || []).filter((asset) => !incomingIds.has(asset.id))];
    const restoredIds = new Set(data.restored_asset_ids || []);
    state.library.assets.forEach((asset) => {
      if (restoredIds.has(asset.id)) {
        asset.excluded = false;
        asset.category = "待确认";
      }
    });
    const sourceAsset = state.library.assets.find((asset) => asset.id === assetId);
    if (sourceAsset && data.asset) Object.assign(sourceAsset, data.asset);
    rebuildCompositionAssetIndex();
    openSlideEditor(projectId, slideNumber);
    setStatus(data.count ? `已拆出 ${data.count} 张独立 PNG 图片` : `这个组合已经拆出 ${data.existing_count || 0} 张独立图片`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function setupSlideRegionMarker(projectId, slideNumber, slide) {
  const wrapper = $("#slideRegionCanvas");
  const previewButton = $("#slidePreviewButton");
  const layer = $("#slideRegionLayer");
  const image = previewButton?.querySelector("img");
  const toggle = $("#slideRegionToggle");
  if (!wrapper || !previewButton || !layer || !image || !toggle) return;
  let marking = false;
  let draft = null;
  const renderRegionBoxes = () => {
    layer.querySelectorAll(".slide-region-box:not(.is-draft)").forEach((box) => box.remove());
    slideManualRegions(slide).forEach((region, index) => {
      const box = document.createElement("div");
      box.className = "slide-region-box";
      box.style.left = `${Number(region.x || 0) * 100}%`;
      box.style.top = `${Number(region.y || 0) * 100}%`;
      box.style.width = `${Number(region.width || 0) * 100}%`;
      box.style.height = `${Number(region.height || 0) * 100}%`;
      box.innerHTML = `<span>${index + 1}</span><button type="button" data-slide-region-delete="${escapeHtml(region.id)}" aria-label="删除这个标记区域" title="删除这个标记区域">×</button>`;
      layer.appendChild(box);
    });
  };
  const syncLayer = () => {
    const wrapperRect = wrapper.getBoundingClientRect();
    const imageRect = image.getBoundingClientRect();
    if (!imageRect.width || !imageRect.height) return;
    layer.style.left = `${Math.max(0, imageRect.left - wrapperRect.left)}px`;
    layer.style.top = `${Math.max(0, imageRect.top - wrapperRect.top)}px`;
    layer.style.width = `${imageRect.width}px`;
    layer.style.height = `${imageRect.height}px`;
    renderRegionBoxes();
  };
  const setMarking = (value) => {
    marking = value;
    layer.classList.toggle("is-active", marking);
    toggle.classList.toggle("is-active", marking);
    toggle.textContent = marking ? "完成标记" : "标记大图区域";
    toggle.setAttribute("aria-pressed", String(marking));
    previewButton.classList.toggle("is-marking", marking);
  };
  const point = (event) => {
    const rect = image.getBoundingClientRect();
    return { x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)), y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height)) };
  };
  const renderDraft = (current) => {
    let draftBox = $("#slideRegionDraft");
    if (!draftBox) {
      draftBox = document.createElement("div");
      draftBox.id = "slideRegionDraft";
      draftBox.className = "slide-region-box is-draft";
      layer.appendChild(draftBox);
    }
    draftBox.style.left = `${Math.min(draft.x, current.x) * 100}%`;
    draftBox.style.top = `${Math.min(draft.y, current.y) * 100}%`;
    draftBox.style.width = `${Math.abs(current.x - draft.x) * 100}%`;
    draftBox.style.height = `${Math.abs(current.y - draft.y) * 100}%`;
  };
  const finishDraft = (event) => {
    if (!draft) return;
    const current = point(event);
    const region = { x: Math.min(draft.x, current.x), y: Math.min(draft.y, current.y), width: Math.abs(current.x - draft.x), height: Math.abs(current.y - draft.y) };
    draft = null;
    $("#slideRegionDraft")?.remove();
    if (region.width < 0.01 || region.height < 0.01) {
      setStatus("请拖出一个完整的图片区域", "error");
      return;
    }
    setMarking(false);
    createSlideRegion(projectId, slideNumber, region);
  };
  toggle.addEventListener("click", () => setMarking(!marking));
  previewButton.addEventListener("click", () => {
    if (!marking) openImageViewer({ url: slide.preview_url, category: "页面预览", source_page: slide.number });
  });
  layer.addEventListener("pointerdown", (event) => {
    if (!marking || event.target.closest("[data-slide-region-delete]")) return;
    event.preventDefault();
    draft = point(event);
    layer.setPointerCapture?.(event.pointerId);
    renderDraft(draft);
  });
  layer.addEventListener("pointermove", (event) => {
    if (marking && draft) {
      event.preventDefault();
      renderDraft(point(event));
    }
  });
  layer.addEventListener("pointerup", (event) => { if (marking && draft) finishDraft(event); });
  layer.addEventListener("pointercancel", () => { draft = null; $("#slideRegionDraft")?.remove(); });
  layer.addEventListener("click", (event) => {
    const button = event.target.closest("[data-slide-region-delete]");
    if (!button) return;
    event.preventDefault();
    event.stopPropagation();
    deleteSlideRegion(projectId, slideNumber, button.dataset.slideRegionDelete);
  });
  image.addEventListener("load", syncLayer);
  window.addEventListener("resize", syncLayer);
  syncLayer();
}

function openSlideEditor(projectId, slideNumber) {
  const project = state.library.projects.find((item) => item.id === projectId);
  const slide = project?.slides?.find((item) => Number(item.number) === Number(slideNumber));
  if (!project || !slide) return;
  closeSlideEditor(false);
  const assets = slideAssets(projectId, slideNumber);
  const currentType = slide.classification?.label || PAGE_TYPES[PAGE_TYPES.length - 1]?.[0] || "";
  const imageCards = assets.length ? assets.map((asset) => `<article class="slide-asset-card ${asset.excluded ? "is-excluded" : ""}">
      <button class="slide-asset-preview" type="button" data-slide-asset-preview="${asset.id}" aria-label="查看图片"><img src="${asset.url}" alt="${escapeHtml(asset.category || "方案图片")}" loading="lazy"></button>
      <div class="slide-asset-body"><div class="slide-asset-source">${asset.excluded ? "已排除" : isStyleReferenceAsset(asset) ? "风格档案" : "图片"} · ${escapeHtml(asset.category || "待确认")}</div>
      <div class="asset-taxonomy"><select class="slide-asset-category" data-slide-asset="${asset.id}" ${asset.excluded ? "disabled" : ""}>${categoryOptions(asset.category || "待确认")}<option value="__exclude__">排除图片</option></select><select class="slide-asset-object-type" data-slide-asset="${asset.id}" ${asset.excluded ? "disabled" : ""}>${objectTypeOptions(asset.category || "待确认", asset.object_type || "")}</select>${assetPageTypeMenu(asset, "slide-asset-page-type")}</div>
      ${asset.excluded ? `<button class="restore-slide-asset ghost-button" data-slide-asset="${asset.id}" type="button">恢复图片</button>` : `<button class="delete-slide-asset" data-slide-asset="${asset.id}" type="button">删除图片</button>`}
      ${asset.is_composite && asset.group_id && Number(asset.group_member_count || 0) > 1 ? `<button class="split-slide-asset ghost-button" data-split-slide-asset="${asset.id}" type="button">拆散组合</button>` : ""}</div>
    </article>`).join("") : `<div class="empty-state compact"><h4>这一页没有提取到图片</h4><p>页面仍可单独分类，后续可在图库中继续补充资料。</p></div>`;
  document.body.insertAdjacentHTML("beforeend", `<div id="slideEditor" class="slide-editor" role="dialog" aria-modal="true" aria-labelledby="slideEditorTitle" tabindex="-1">
    <div class="slide-editor-panel"><div class="slide-editor-head"><div><span class="section-kicker">页面编辑</span><h3 id="slideEditorTitle">第 ${slide.number} 页 · 页面与图片</h3></div><div class="slide-editor-head-actions"><button id="slideRecognize" class="ghost-button" type="button">补识别本页</button><button id="closeSlideEditor" class="ghost-button icon-button" type="button" aria-label="关闭">×</button></div></div>
      <div class="slide-editor-main"><div id="slideRegionCanvas" class="slide-editor-preview-wrap"><button id="slidePreviewButton" class="slide-editor-preview" type="button" ${slide.preview_url ? "" : "disabled"}>${slide.preview_url ? `<img src="${slide.preview_url}" alt="第 ${slide.number} 页大图预览">` : `<span>暂无页面预览</span>`}</button>${slide.preview_url ? `<div id="slideRegionLayer" class="slide-region-layer" aria-label="大图标记区域"></div><div class="slide-region-tools"><button id="slideRegionToggle" class="ghost-button" type="button" aria-pressed="false">标记大图区域</button><span>${slideManualRegions(slide).length ? `已标记 ${slideManualRegions(slide).length} 个区域` : "漏识别时可在大图上拖出图片区域"}</span></div>` : ""}</div><div class="slide-editor-page-fields"><label class="filter-control"><span>这一页的代表内容</span><select id="slideClassification" class="small-select">${pageTypeOptions(currentType)}</select></label><p class="slide-editor-text">${escapeHtml(slide.text || "未提取到文字")}</p><div class="slide-editor-hint">页面分类会作为后续方案制作的可选内容；图片分类可单独保存。</div></div></div>
      <div class="slide-editor-assets-heading"><div><span class="section-kicker">本页图片</span><h4>${assets.length} 张图片，可逐张分类或删除</h4></div></div><div class="slide-asset-grid">${imageCards}</div>
    </div></div>`);
  $("#closeSlideEditor").addEventListener("click", () => closeSlideEditor());
  $("#slideRecognize").addEventListener("click", () => startSlideRecognition(projectId, slideNumber, $("#slideRecognize")));
  $("#slideEditor").addEventListener("click", (event) => { if (event.target.id === "slideEditor") closeSlideEditor(); });
  $("#slideClassification").addEventListener("change", (event) => saveSlideClassification(projectId, slideNumber, event.target));
  if (slide.preview_url) setupSlideRegionMarker(projectId, slideNumber, slide);
  $$("[data-slide-asset-preview]").forEach((button) => button.addEventListener("click", () => {
    const asset = state.library.assets.find((item) => item.id === button.dataset.slideAssetPreview);
    if (asset) openImageViewer(asset);
  }));
  $$(".slide-asset-category").forEach((select) => select.addEventListener("change", () => {
    if (select.value === "__exclude__") {
      saveSlideAsset(select.dataset.slideAsset, { excluded: true, category: "待确认" }, projectId, slideNumber);
    } else {
      saveSlideAsset(select.dataset.slideAsset, { category: select.value }, projectId, slideNumber);
    }
  }));
  $$(".slide-asset-object-type").forEach((select) => select.addEventListener("change", () => saveSlideAsset(select.dataset.slideAsset, { object_type: select.value }, projectId, slideNumber)));
  $$(".slide-asset-page-type").forEach((input) => input.addEventListener("change", () => {
    const pageTypes = $$(".slide-asset-page-type", $("#slideEditor")).filter((item) => item.dataset.asset === input.dataset.asset && item.checked).map((item) => item.value);
    saveSlideAsset(input.dataset.asset, { page_types: pageTypes }, projectId, slideNumber);
  }));
  $$(".delete-slide-asset").forEach((button) => button.addEventListener("click", () => {
    if (window.confirm("将这张图片移入已排除列表，是否继续？")) saveSlideAsset(button.dataset.slideAsset, { excluded: true, category: "待确认" }, projectId, slideNumber);
  }));
  $$(".restore-slide-asset").forEach((button) => button.addEventListener("click", () => saveSlideAsset(button.dataset.slideAsset, { excluded: false, category: "待确认" }, projectId, slideNumber)));
  $$('[data-split-slide-asset]').forEach((button) => button.addEventListener("click", () => splitSlideAsset(button.dataset.splitSlideAsset, projectId, slideNumber)));
  activateDialogFocus($("#slideEditor"), "#closeSlideEditor");
}

function closeSlideEditor(restoreFocus = true) {
  const editor = $("#slideEditor");
  if (!editor) return;
  deactivateDialogFocus(editor, restoreFocus);
  editor.remove();
}

function compositionPageTypeOptions(selected) {
  return PAGE_TYPES.map(([key, label]) => `<option value="${key}" ${selected === key ? "selected" : ""}>${escapeHtml(label)}</option>`).join("");
}

function learnedTemplateProjects() {
  return (state.library.projects || []).filter((project) => project.template_saved || project.template_learned || projectStorageMode(project) === "template");
}

function compositionTemplateOptions() {
  return `<option value="">选择已学习模板</option>${learnedTemplateProjects().map((project) => `<option value="${project.id}" ${state.compositionTemplateProjectId === project.id ? "selected" : ""}>${escapeHtml(project.name)}</option>`).join("")}`;
}

function compositionSourceOptions(page) {
  const project = state.library.projects.find((item) => item.id === state.compositionTemplateProjectId);
  if (!project) return `<option value="">先选择整套方案模板</option>`;
  const selectedPages = projectSlideNumbers(project, "template_page_numbers");
  return `<option value="0">选择模板页面</option>${(project.slides || []).filter((slide) => !slide.deleted && selectedPages.has(Number(slide.number))).map((slide) => `<option value="${slide.number}" ${Number(page.slide_number) === Number(slide.number) ? "selected" : ""}>第 ${slide.number} 页 · ${escapeHtml(slide.classification?.label || "待确认")}</option>`).join("")}`;
}

function compositionTemplateSlide(page) {
  const project = state.library.projects.find((item) => item.id === state.compositionTemplateProjectId);
  return (project?.template_profile?.slides || []).find((slide) => Number(slide.number) === Number(page.slide_number)) || null;
}

function compositionSlotKey(slot) {
  return (slot?.shape_path || []).map((value) => String(value)).join(":");
}

function compositionTemplateSlots(page) {
  return ((compositionTemplateSlide(page)?.layout || {}).elements || []).filter((slot) => slot.kind === "image" && Array.isArray(slot.shape_path) && slot.shape_path.length);
}

function compositionSlotAsset(page, slot) {
  const assetId = page.slot_assignments?.[compositionSlotKey(slot)] || "";
  return (state.library.assets || []).find((asset) => String(asset.id) === String(assetId)) || null;
}

function compositionSlotCandidates(page, slot, style = "all") {
  const requiredCategory = String(slot.required_category || "").trim();
  const requiredType = String(slot.required_object_type || "").trim();
  const requiredSubcategory = String(slot.required_subcategory || "").trim();
  return compositionIndexedAssets(page.type).filter((asset) => {
    if (style !== "all" && String(asset.style || "未指定风格") !== style) return false;
    if (requiredCategory && String(asset.category || "") !== requiredCategory) return false;
    if (requiredType && !["待确认", "其他", "无"].includes(requiredType) && String(asset.object_type || "") !== requiredType) return false;
    if (requiredSubcategory && !["待确认", "其他", "无"].includes(requiredSubcategory) && String(asset.subcategory || "") !== requiredSubcategory) return false;
    return true;
  }).slice(0, 60);
}

function compositionPreviewAspectRatio(page) {
  const ratio = Number(page?.perspective?.canvas_aspect_ratio || 0);
  return Number.isFinite(ratio) && ratio >= 0.5 && ratio <= 3 ? ratio : 16 / 9;
}

function compositionPreviewMarkup(page) {
  if (!page.slide_number) return `<div class="composition-preview-empty">先选择模板页，Mur Design 会自动按槽位分类搭配。</div>`;
  const slots = compositionTemplateSlots(page);
  const image = page.preview_url ? `<img src="${escapeHtml(page.preview_url)}" alt="${escapeHtml(page.label || "方案页预览")}" loading="lazy">` : `<div class="composition-preview-empty">${state.compositionPreviewBusy ? "正在更新预览…" : "等待预览"}</div>`;
  const overlays = slots.map((slot, index) => {
    const left = Math.max(0, Number(slot.left || 0) * 100);
    const top = Math.max(0, Number(slot.top || 0) * 100);
    const width = Math.max(1, Number(slot.width || 0) * 100);
    const height = Math.max(1, Number(slot.height || 0) * 100);
    const key = compositionSlotKey(slot);
    const asset = compositionSlotAsset(page, slot);
    const locked = (page.locked_slots || []).includes(key);
    return `<button class="composition-slot-button ${locked ? "is-locked" : ""}" type="button" data-composition-slot="${escapeHtml(key)}" style="left:${left}%;top:${top}%;width:${width}%;height:${height}%" title="点击替换 ${escapeHtml(slot.required_object_type || slot.required_category || `图片 ${index + 1}`)}"><span>${escapeHtml(asset?.object_type || asset?.category || slot.required_object_type || "图片")}</span>${locked ? "<b>锁定</b>" : ""}</button>`;
  }).join("");
  return `<div class="composition-preview-wrap"><div class="composition-preview-image" style="--composition-preview-aspect:${compositionPreviewAspectRatio(page)}">${image}<div class="composition-slot-overlay">${overlays}</div></div><div class="composition-preview-hint">点击画布中的单品即可替换，已锁定的单品不会被重新搭配覆盖。</div></div>`;
}

function compositionReplacementMarkup(page) {
  const replacement = state.compositionReplacement;
  if (!replacement || replacement.pageId !== page.id) return "";
  const slot = compositionTemplateSlots(page).find((item) => compositionSlotKey(item) === replacement.slotKey);
  if (!slot) return "";
  const styles = [...new Set(compositionSlotCandidates(page, slot).map((asset) => asset.style || "未指定风格"))].sort((a, b) => a.localeCompare(b, "zh-CN"));
  const selectedStyle = replacement.style || "all";
  const candidates = compositionSlotCandidates(page, slot, selectedStyle);
  const current = compositionSlotAsset(page, slot);
  return `<aside class="composition-replacement-panel"><div class="composition-replacement-head"><div><span class="section-kicker">替换当前单品</span><strong>${escapeHtml(slot.required_object_type || slot.required_category || "图片")}</strong></div><button class="ghost-button composition-close-replacement" type="button">关闭</button></div><div class="composition-replacement-filters"><label class="filter-control"><span>风格索引</span><select class="small-select composition-replacement-style"><option value="all">全部风格</option>${styles.map((style) => `<option value="${escapeHtml(style)}" ${style === selectedStyle ? "selected" : ""}>${escapeHtml(style)}</option>`).join("")}</select></label><span>${candidates.length} 个可替换素材</span></div><div class="composition-replacement-grid">${candidates.length ? candidates.map((asset) => `<button class="composition-replacement-asset ${String(current?.id) === String(asset.id) ? "is-current" : ""}" type="button" data-composition-replacement="${escapeHtml(asset.id)}"><img src="${escapeHtml(asset.url)}" alt="" loading="lazy"><span>${escapeHtml(asset.object_type || asset.subcategory || asset.category || "待确认")}</span><small>${escapeHtml(asset.style || "未指定风格")}</small></button>`).join("") : `<div class="composition-empty">当前页面没有同类可替换素材。</div>`}</div></aside>`;
}

function compositionPreviewIsReady(templateProjectId, pages, previewBusy = false, previewError = "") {
  return Boolean(templateProjectId)
    && previewBusy !== true
    && !String(previewError || "").trim()
    && Array.isArray(pages)
    && pages.length > 0
    && pages.every((page) => Number(page.slide_number) > 0
      && Boolean(String(page.preview_url || "").trim())
      && ((Array.isArray(page.sources) && page.sources.length > 0) || Object.keys(page.slot_assignments || {}).length > 0));
}

function confirmCompositionPreview() {
  const ready = compositionPreviewIsReady(
    state.compositionTemplateProjectId,
    state.compositionPages,
    state.compositionPreviewBusy,
    state.compositionPreviewError,
  );
  state.compositionConfirmed = ready;
  renderComposition();
  return ready;
}

function removeCompositionPage(pageId) {
  state.compositionPages = state.compositionPages.filter((item) => item.id !== pageId);
  state.compositionConfirmed = false;
  renderComposition();
  persistComposition();
}

function compositionCanExport(templateProjectId, pages, confirmed = false, assets = []) {
  if (confirmed !== true || !compositionPreviewIsReady(templateProjectId, pages)) return false;
  const assetsById = new Map((Array.isArray(assets) ? assets : []).map((asset) => [String(asset?.id || ""), asset]));
  return pages.every((page) => {
    const sourceIds = [...new Set([...(Array.isArray(page.sources) ? page.sources : []), ...Object.values(page.slot_assignments || {})].map(String).filter(Boolean))];
    const hasPendingAsset = page.pending === true || page.export_blocked === true || sourceIds.some((id) => {
      const asset = assetsById.get(id);
      return asset && (asset.review_state === "pending" || ["待确认", "其他/待确认"].includes(String(asset.category || "").trim()));
    });
    const hasMissingAsset = Array.isArray(assets) && assets.length > 0 && sourceIds.some((id) => !assetsById.has(id));
    return !hasPendingAsset && !hasMissingAsset && sourceIds.length > 0;
  });
}

function changeCompositionTemplate(event) {
  const nextId = event.target.value;
  if (nextId === state.compositionTemplateProjectId) return;
  if (state.compositionPages.length && state.compositionTemplateProjectId && !window.confirm("更换整套方案模板会清空每页已选的模板页面，是否继续？")) {
    event.target.value = state.compositionTemplateProjectId;
    return;
  }
  state.compositionTemplateProjectId = nextId;
  state.compositionPages.forEach((page) => { page.slide_number = 0; page.sources = []; page.slot_assignments = {}; page.locked_slots = []; page.preview_url = ""; });
  renderComposition();
  requestCompositionPreview();
}

function renderComposition() {
  const target = $("#compositionList");
  const templateSelect = $("#compositionTemplate");
  const addButton = $("#addCompositionPage");
  const exportButton = $("#exportCompositionPpt");
  if (!target || !templateSelect || !addButton || !exportButton) return;
  const templates = learnedTemplateProjects();
  if (!templates.some((project) => project.id === state.compositionTemplateProjectId)) state.compositionTemplateProjectId = "";
  const previewCanBeConfirmed = compositionPreviewIsReady(state.compositionTemplateProjectId, state.compositionPages, state.compositionPreviewBusy, state.compositionPreviewError);
  templateSelect.innerHTML = compositionTemplateOptions();
  templateSelect.value = state.compositionTemplateProjectId;
  templateSelect.onchange = changeCompositionTemplate;
  addButton.disabled = !state.compositionTemplateProjectId;
  exportButton.disabled = state.compositionPreviewBusy || !compositionCanExport(state.compositionTemplateProjectId, state.compositionPages, state.compositionConfirmed, state.library.assets);
  if (!state.compositionTemplateProjectId) {
    target.innerHTML = `<div class="empty-state compact"><div class="empty-icon">⌘</div><h4>先选择一份已学习模板</h4><p>请先在方案储存中选择“学习方案模板”，再为整套方案逐页添加。</p></div>`;
    return;
  }
  if (!state.compositionPages.length) {
    target.innerHTML = `<div class="empty-state compact"><div class="empty-icon">＋</div><h4>方案制作还是空的</h4><p>点击右上角“新增方案页”，再为这一页选择模板页面。</p></div>`;
    return;
  }
  target.innerHTML = `<div class="composition-confirm-bar ${state.compositionConfirmed ? "is-confirmed" : ""}"><span>${state.compositionPreviewBusy ? "正在更新预览…" : state.compositionPreviewError ? escapeHtml(state.compositionPreviewError) : state.compositionConfirmed ? "预览已确认，可以导出" : "预览已更新，确认后才能导出"}</span><div class="composition-confirm-actions"><span>${state.compositionPages.length} 页</span><button id="confirmCompositionPreview" class="ghost-button compact-button" type="button" ${state.compositionConfirmed || !previewCanBeConfirmed ? "disabled" : ""}>${state.compositionConfirmed ? "预览已确认" : "确认当前预览"}</button></div></div>${state.compositionPages.map((page, index) => `<article class="composition-card" data-composition-page="${page.id}">
    <div class="composition-card-head"><span class="composition-index">${index + 1}</span><select class="small-select composition-type" data-composition-field="type">${compositionPageTypeOptions(page.type)}</select><div class="composition-card-actions"><button class="ghost-button composition-reroll" type="button" ${page.slide_number ? "" : "disabled"}>重新搭配本页</button><button class="ghost-button composition-remove" type="button">删除此页</button></div></div>
    <div class="composition-fields composition-template-page-field"><label class="filter-control"><span>调用模板页面</span><select class="small-select composition-slide" data-composition-field="slide_number">${compositionSourceOptions(page)}</select></label><div class="composition-template-summary"><span>整套方案模板</span><strong>${escapeHtml(learnedTemplateProjects().find((project) => project.id === state.compositionTemplateProjectId)?.name || "未选择")}</strong></div></div>
    <div class="composition-editor"><div>${compositionPreviewMarkup(page)}</div><div class="composition-slot-list">${compositionTemplateSlots(page).map((slot, slotIndex) => { const key = compositionSlotKey(slot); const asset = compositionSlotAsset(page, slot); const locked = (page.locked_slots || []).includes(key); return `<div class="composition-slot-row"><button class="composition-slot-select ${state.compositionReplacement?.pageId === page.id && state.compositionReplacement?.slotKey === key ? "is-active" : ""}" type="button" data-composition-slot="${escapeHtml(key)}"><span>${slotIndex + 1}. ${escapeHtml(slot.required_object_type || slot.required_category || "图片")}</span><small>${escapeHtml(asset?.object_type || asset?.category || "待确认")}</small></button><button class="composition-slot-lock ${locked ? "is-locked" : ""}" type="button" data-composition-lock="${escapeHtml(key)}">${locked ? "解锁" : "锁定"}</button></div>`; }).join("") || `<div class="composition-empty">选择模板页后显示图片槽位。</div>`}</div></div>
    ${compositionReplacementMarkup(page)}
  </article>`).join("")}`;
  $("#confirmCompositionPreview")?.addEventListener("click", confirmCompositionPreview);
  $$(".composition-card").forEach((card) => {
    const previewPage = state.compositionPages.find((item) => item.id === card.dataset.compositionPage);
    card.querySelector(".composition-preview-image")?.style.setProperty("aspect-ratio", String(compositionPreviewAspectRatio(previewPage)));
  });
  $$(".composition-card").forEach((card) => {
    const page = state.compositionPages.find((item) => item.id === card.dataset.compositionPage);
    if (!page) return;
    card.querySelector(".composition-remove").addEventListener("click", () => removeCompositionPage(page.id));
    card.querySelector(".composition-type").addEventListener("change", (event) => { page.type = event.target.value; page.label = PAGE_TYPES.find(([key]) => key === page.type)?.[1] || "其他/待确认"; page.sources = []; page.slot_assignments = {}; page.locked_slots = []; page.preview_url = ""; requestCompositionPreview(); });
    card.querySelector(".composition-slide").addEventListener("change", (event) => { page.slide_number = Number(event.target.value) || 0; page.sources = []; page.slot_assignments = {}; page.locked_slots = []; page.preview_url = ""; requestCompositionPreview(); });
    $$("[data-composition-slot]", card).forEach((button) => button.addEventListener("click", () => { state.compositionReplacement = { pageId: page.id, slotKey: button.dataset.compositionSlot, style: "all" }; renderComposition(); }));
    $$("[data-composition-lock]", card).forEach((button) => button.addEventListener("click", () => { const key = button.dataset.compositionLock; const locks = new Set(page.locked_slots || []); if (locks.has(key)) locks.delete(key); else locks.add(key); page.locked_slots = [...locks]; state.compositionConfirmed = false; persistComposition(); renderComposition(); }));
    card.querySelector(".composition-reroll")?.addEventListener("click", () => { page.variation = Number(page.variation || 0) + 1; requestCompositionPreview(); });
    card.querySelector(".composition-close-replacement")?.addEventListener("click", () => { state.compositionReplacement = null; renderComposition(); });
    card.querySelector(".composition-replacement-style")?.addEventListener("change", (event) => { if (state.compositionReplacement) state.compositionReplacement.style = event.target.value; renderComposition(); });
    $$("[data-composition-replacement]", card).forEach((button) => button.addEventListener("click", () => replaceCompositionSlot(page, state.compositionReplacement?.slotKey, button.dataset.compositionReplacement)));
  });
}

async function replaceCompositionSlot(page, slotKey, assetId) {
  if (!page || !slotKey || !assetId) return;
  page.slot_assignments = { ...(page.slot_assignments || {}), [slotKey]: assetId };
  page.sources = [...new Set([...(page.sources || []), assetId])];
  page.locked_slots = [...new Set([...(page.locked_slots || []), slotKey])];
  state.compositionReplacement = null;
  await requestCompositionPreview();
}

let compositionPreviewRequestId = 0;
async function requestCompositionPreview() {
  if (!state.compositionTemplateProjectId) {
    state.compositionConfirmed = false;
    renderComposition();
    return;
  }
  const requestId = ++compositionPreviewRequestId;
  state.compositionConfirmed = false;
  state.compositionPreviewBusy = true;
  state.compositionPreviewError = "";
  renderComposition();
  try {
    const response = await fetch("/api/composition/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ template_project_id: state.compositionTemplateProjectId, pages: state.compositionPages }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "预览生成失败");
    if (requestId !== compositionPreviewRequestId) return;
    state.compositionPages = Array.isArray(data.pages) ? data.pages : state.compositionPages;
    await persistComposition(true);
  } catch (error) {
    if (requestId === compositionPreviewRequestId) state.compositionPreviewError = error.message;
  } finally {
    if (requestId === compositionPreviewRequestId) {
      state.compositionPreviewBusy = false;
      renderComposition();
    }
  }
}

async function exportCompositionPpt() {
  if (!compositionCanExport(state.compositionTemplateProjectId, state.compositionPages, state.compositionConfirmed, state.library.assets)) {
    setStatus("请先完成预览并确认每一页", "error");
    return;
  }
  if (!window.confirm("预览中的页面和单品都已确认，是否导出 PPT？")) return;
  const button = $("#exportCompositionPpt");
  try {
    button.disabled = true;
    state.compositionConfirmed = true;
    renderComposition();
    setStatus("Mur Design 正在生成 PPT");
    const response = await fetch("/api/composition/export", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirmed: true }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "生成 PPT 失败");
    const link = document.createElement("a");
    link.href = data.url;
    link.download = data.filename || "Mur Design.pptx";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setStatus(`PPT 已生成：${data.slide_count || 0} 页，替换 ${data.replaced_count || 0} 张图片`, "success");
  } catch (error) {
    state.compositionConfirmed = false;
    setStatus(error.message, "error");
  } finally {
    button.disabled = !compositionCanExport(state.compositionTemplateProjectId, state.compositionPages, state.compositionConfirmed, state.library.assets);
  }
}

async function persistComposition(quiet = false) {
  try {
    const response = await fetch("/api/composition", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ template_project_id: state.compositionTemplateProjectId, pages: state.compositionPages }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "方案制作保存失败");
    state.compositionTemplateProjectId = data.template_project_id || state.compositionTemplateProjectId;
    state.compositionPages = data.pages || [];
    if (!quiet) setStatus("方案制作已保存", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function loadComposition() {
  const response = await fetch("/api/composition", { cache: "no-store" });
  const data = await response.json();
  state.compositionTemplateProjectId = data.template_project_id || "";
  state.compositionPages = Array.isArray(data.pages) ? data.pages : [];
}

function addCompositionPage() {
  if (!state.compositionTemplateProjectId) return;
  state.compositionPages.push({ id: `page-${Date.now()}-${state.compositionPages.length + 1}`, order: state.compositionPages.length + 1, type: PAGE_TYPES[0]?.[0] || "other", label: PAGE_TYPES[0]?.[1] || "其他/待确认", slide_number: 0, sources: [], slot_assignments: {}, locked_slots: [], variation: 0, preview_url: "" });
  state.compositionConfirmed = false;
  renderComposition();
  persistComposition();
}

function objectTypeOptionsForFilter(category) {
  if (!category || category === "all" || category === "__excluded__") {
    return [...new Set(Object.values(OBJECT_TYPES).flat().filter(Boolean))];
  }
  return [...(OBJECT_TYPES[category] || [])];
}

function populateObjectTypeFilter(reset = false) {
  const objectTypeSelect = $("#objectTypeFilter");
  const categorySelect = $("#categoryFilter");
  if (!objectTypeSelect || !categorySelect) return;
  const options = objectTypeOptionsForFilter(categorySelect.value);
  const previous = reset ? "all" : (objectTypeSelect.value || "all");
  objectTypeSelect.innerHTML = `<option value="all">全部小类</option>${options.map((item) => `<option value="${escapeHtml(item)}">${escapeHtml(item)}</option>`).join("")}`;
  objectTypeSelect.value = !reset && options.includes(previous) ? previous : "all";
}

function populateAssetFilters() {
  const styleSelect = $("#styleFilter");
  const projectSelect = $("#projectFilter");
  const pageTypeSelect = $("#pageTypeFilter");
  const categorySelect = $("#categoryFilter");
  const selectedStyle = styleSelect.value || "all";
  const selectedProject = projectSelect.value || "all";
  const styles = [...new Set((state.library.projects || []).map((project) => project.style || "未指定风格"))].sort((a, b) => a.localeCompare(b, "zh-CN"));
  styleSelect.innerHTML = `<option value="all">全部风格</option>${styles.map((style) => `<option value="${escapeHtml(style)}">${escapeHtml(style)}</option>`).join("")}`;
  styleSelect.value = styles.includes(selectedStyle) ? selectedStyle : "all";
  const projects = (state.library.projects || []).filter((project) => styleSelect.value === "all" || (project.style || "未指定风格") === styleSelect.value);
  projectSelect.innerHTML = `<option value="all">全部项目</option>${projects.map((project) => `<option value="${project.id}">${escapeHtml(project.name)}</option>`).join("")}`;
  projectSelect.value = projects.some((project) => project.id === selectedProject) ? selectedProject : "all";
  const selectedCategory = categorySelect.value || "all";
  categorySelect.innerHTML = `<option value="all">全部类型</option>${CATEGORIES.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join("")}<option value="__excluded__">已排除</option>`;
  categorySelect.value = CATEGORIES.includes(selectedCategory) || selectedCategory === "__excluded__" ? selectedCategory : "all";
  populateObjectTypeFilter(false);
  const selectedPageType = pageTypeSelect.value || "all";
  pageTypeSelect.innerHTML = `<option value="all">全部页面用途</option>${PAGE_TYPES.map(([key, label]) => `<option value="${key}">${escapeHtml(label)}</option>`).join("")}`;
  pageTypeSelect.value = PAGE_TYPES.some(([key]) => key === selectedPageType) ? selectedPageType : "all";
}

function assetMatchesCommonFilters(asset) {
  const query = $("#assetSearch").value.trim().toLowerCase();
  const category = $("#categoryFilter").value;
  const objectType = $("#objectTypeFilter")?.value || "all";
  const style = $("#styleFilter").value;
  const projectId = $("#projectFilter").value;
  const pageType = $("#pageTypeFilter").value;
  const display = isReviewPending(asset) ? classificationView(asset) : asset;
  const searchable = `${asset.style || ""} ${asset.source_name || ""} ${display.category || ""} ${display.object_type || ""} ${display.subcategory || ""} ${asset.classification_reason || ""} ${assetPageTypes(display).map((key) => PAGE_TYPES.find(([item]) => item === key)?.[1] || key).join(" ")} ${(asset.tags || []).join(" ")}`.toLowerCase();
  const categoryMatch = category === "all" || category === "__excluded__" || (display.category || "待确认") === category;
  const objectTypeMatch = objectType === "all" || (display.object_type || display.subcategory || "") === objectType;
  const styleMatch = style === "all" || (asset.style || "未指定风格") === style;
  const projectMatch = projectId === "all" || asset.project_id === projectId;
  const pageTypeMatch = pageType === "all" || assetMatchesPageType(display, pageType);
  return categoryMatch && objectTypeMatch && styleMatch && projectMatch && pageTypeMatch && (!query || searchable.includes(query));
}

function assetTabBucket(asset) {
  if (isReviewPending(asset)) return "pending";
  if (asset.excluded) return "excluded";
  const cat = String(asset.category || "").trim();
  return !cat || cat === "待确认" ? "pending" : "classified";
}

function updateAssetTabCounts() {
  const counts = { pending: 0, classified: 0, excluded: 0 };
  (state.library.assets || []).forEach((asset) => {
    if (!assetIsStored(asset) || isStyleReferenceAsset(asset)) return;
    counts[assetTabBucket(asset)] += 1;
  });
  const pendingEl = $("#assetTabPendingCount");
  const classifiedEl = $("#assetTabClassifiedCount");
  const excludedEl = $("#assetTabExcludedCount");
  if (pendingEl) pendingEl.textContent = String(counts.pending);
  if (classifiedEl) classifiedEl.textContent = String(counts.classified);
  if (excludedEl) excludedEl.textContent = String(counts.excluded);
  $$("[data-asset-tab]").forEach((tab) => {
    const active = tab.dataset.assetTab === state.assetTab;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", active ? "true" : "false");
  });
}

function setAssetTab(tab) {
  if (!["pending", "classified", "excluded"].includes(tab)) return;
  state.assetTab = tab;
  const categorySelect = $("#categoryFilter");
  if (categorySelect && tab !== "excluded" && categorySelect.value === "__excluded__") {
    categorySelect.value = "all";
    populateObjectTypeFilter(true);
  }
  state.selectedAssetIds.clear();
  renderAssets();
}

function filteredAssets() {
  return (state.library.assets || []).filter((asset) => {
    if (!assetIsStored(asset)) return false;
    if (isReviewPending(asset)) return false;
    if (isStyleReferenceAsset(asset)) return false;
    if (assetTabBucket(asset) !== state.assetTab) return false;
    return assetMatchesCommonFilters(asset);
  });
}

function pendingReviewAssets() {
  if (state.assetTab !== "pending") return [];
  return (state.library.assets || []).filter((asset) => {
    if (!isReviewPending(asset) || !assetIsStored(asset) || isStyleReferenceAsset(asset)) return false;
    return assetMatchesCommonFilters(asset);
  });
}

function categoryOptions(selected) {
  const normalized = normalizeDisplayCategory(selected);
  return CATEGORIES.map((category) => `<option value="${escapeHtml(category)}" ${normalized === category ? "selected" : ""}>${escapeHtml(category)}</option>`).join("");
}

function taxonomyModalHtml() {
  return `<div id="taxonomyModal" class="taxonomy-modal" role="dialog" aria-modal="true" aria-labelledby="taxonomyTitle" tabindex="-1"><div class="taxonomy-dialog"><div class="taxonomy-dialog-head"><div><span class="section-kicker">分类设置</span><h3 id="taxonomyTitle">编辑图片分类选项</h3></div><button id="taxonomyClose" class="ghost-button icon-button" type="button" aria-label="关闭">×</button></div><p class="taxonomy-note">“待确认”用于接收未确定图片，不能删除；其他大类都可尝试删除，但已有图片或人工记忆使用时会提示先重新分类。</p><div class="taxonomy-add-row"><input id="newTaxonomyCategory" class="small-input" type="text" placeholder="新增一级分类"><button id="addTaxonomyCategory" class="ghost-button" type="button">新增分类</button></div><div id="taxonomyCategoryList" class="taxonomy-category-list"></div></div></div>`;
}

function clearTaxonomyDragState() {
  $$(".taxonomy-category.is-dragging, .taxonomy-type-row.is-dragging, .taxonomy-category.is-drag-over, .taxonomy-type-row.is-drag-over").forEach((item) => item.classList.remove("is-dragging", "is-drag-over"));
  taxonomyDragState = null;
}

function taxonomyDropDestinationIndex(sourceIndex, targetIndex) {
  if (!Number.isInteger(sourceIndex) || !Number.isInteger(targetIndex) || sourceIndex < 0 || targetIndex < 0) return sourceIndex;
  return targetIndex;
}

function taxonomyKeyboardDestinationIndex(sourceIndex, direction, length) {
  if (!Number.isInteger(sourceIndex) || !Number.isInteger(length) || length < 1) return sourceIndex;
  const delta = direction === "up" ? -1 : direction === "down" ? 1 : 0;
  return Math.min(length - 1, Math.max(0, sourceIndex + delta));
}

function bindTaxonomyDragAndDrop() {
  const list = $("#taxonomyCategoryList");
  if (!list) return;
  $$(".taxonomy-type-row", list).forEach((row) => {
    row.addEventListener("dragstart", (event) => {
      event.stopPropagation();
      if (event.target.closest("button, input")) {
        event.preventDefault();
        return;
      }
      taxonomyDragState = { kind: "object_type", category: row.dataset.category, value: row.dataset.taxonomyType };
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", row.dataset.taxonomyType);
      row.classList.add("is-dragging");
    });
    row.addEventListener("dragover", (event) => {
      if (taxonomyDragState?.kind !== "object_type" || taxonomyDragState.category !== row.dataset.category || taxonomyDragState.value === row.dataset.taxonomyType) return;
      event.preventDefault();
      event.stopPropagation();
      row.classList.add("is-drag-over");
    });
    row.addEventListener("dragleave", () => row.classList.remove("is-drag-over"));
    row.addEventListener("drop", (event) => {
      if (taxonomyDragState?.kind !== "object_type" || taxonomyDragState.category !== row.dataset.category) return;
      event.preventDefault();
      event.stopPropagation();
      const section = row.closest(".taxonomy-category");
      const items = section ? $$(".taxonomy-type-row", section) : [];
      const sourceIndex = items.findIndex((item) => item.dataset.taxonomyType === taxonomyDragState.value);
      const targetIndex = items.indexOf(row);
      const destination = taxonomyDropDestinationIndex(sourceIndex, targetIndex);
      const drag = taxonomyDragState;
      clearTaxonomyDragState();
      if (sourceIndex >= 0 && destination !== sourceIndex) {
        updateTaxonomy({ action: "reorder_object_type", category: drag.category, object_type: drag.value, target_index: destination });
      }
    });
    row.addEventListener("dragend", clearTaxonomyDragState);
    row.addEventListener("keydown", (event) => {
      if (event.target !== row || !["ArrowUp", "ArrowDown"].includes(event.key)) return;
      event.preventDefault();
      const section = row.closest(".taxonomy-category");
      const items = section ? $$(".taxonomy-type-row", section) : [];
      const sourceIndex = items.indexOf(row);
      const direction = event.key === "ArrowUp" ? "up" : "down";
      const destination = taxonomyKeyboardDestinationIndex(sourceIndex, direction, items.length);
      if (sourceIndex >= 0 && destination !== sourceIndex) {
        updateTaxonomy({ action: "reorder_object_type", category: row.dataset.category, object_type: row.dataset.taxonomyType, target_index: destination });
      }
    });
  });
}

function renderTaxonomyModal() {
  const list = $("#taxonomyCategoryList");
  if (!list) return;
  list.innerHTML = CATEGORIES.map((category, index) => {
    const protectedCategory = SYSTEM_CATEGORIES.has(category);
    const deletableCategory = category !== "待确认";
    const types = OBJECT_TYPES[category] || [];
    return `<section class="taxonomy-category"><div class="taxonomy-category-head"><strong>${escapeHtml(category)}</strong><span>${protectedCategory ? "系统分类" : "自定义"}</span><div class="taxonomy-actions"><button class="taxonomy-move-category" data-category="${escapeHtml(category)}" data-direction="up" type="button" title="上移分类" aria-label="上移分类" ${index === 0 ? "disabled" : ""}>↑</button><button class="taxonomy-move-category" data-category="${escapeHtml(category)}" data-direction="down" type="button" title="下移分类" aria-label="下移分类" ${index === CATEGORIES.length - 1 ? "disabled" : ""}>↓</button><button class="taxonomy-edit-category" data-category="${escapeHtml(category)}" type="button">编辑</button>${deletableCategory ? `<button class="taxonomy-delete-category" data-category="${escapeHtml(category)}" type="button" title="删除空分类">删除</button>` : ""}</div></div><div class="taxonomy-types">${types.length ? types.map((type, typeIndex) => `<div class="taxonomy-type-row" draggable="true" tabindex="0" aria-label="分类项：${escapeHtml(type)}，可用上下箭头排序" data-taxonomy-type="${escapeHtml(type)}" data-category="${escapeHtml(category)}"><span class="taxonomy-drag-handle" title="拖动排序" aria-hidden="true">⠿</span><span>${escapeHtml(type)}</span><button class="taxonomy-move-type" data-category="${escapeHtml(category)}" data-type="${escapeHtml(type)}" data-taxonomy-direction="up" type="button" title="上移子分类" aria-label="上移子分类" ${typeIndex === 0 ? "disabled" : ""}>↑</button><button class="taxonomy-move-type" data-category="${escapeHtml(category)}" data-type="${escapeHtml(type)}" data-taxonomy-direction="down" type="button" title="下移子分类" aria-label="下移子分类" ${typeIndex === types.length - 1 ? "disabled" : ""}>↓</button><button class="taxonomy-edit-type" data-category="${escapeHtml(category)}" data-type="${escapeHtml(type)}" type="button">编辑</button><button class="taxonomy-delete-type" data-category="${escapeHtml(category)}" data-type="${escapeHtml(type)}" type="button">删除</button></div>`).join("") : `<span class="taxonomy-empty">暂无子分类</span>`}</div><div class="taxonomy-type-add"><input class="taxonomy-new-type" data-category="${escapeHtml(category)}" type="text" placeholder="新增子分类"><button class="taxonomy-add-type" data-category="${escapeHtml(category)}" type="button">＋</button></div></section>`;
  }).join("");
  bindTaxonomyDragAndDrop();
  $$(".taxonomy-move-category").forEach((button) => button.addEventListener("click", () => updateTaxonomy({ action: "move_category", category: button.dataset.category, direction: button.dataset.direction })));
  $$(".taxonomy-edit-category").forEach((button) => button.addEventListener("click", () => {
    const value = window.prompt("输入新的分类名称", button.dataset.category);
    if (value && value.trim() && value.trim() !== button.dataset.category) updateTaxonomy({ action: "rename_category", category: button.dataset.category, new_category: value.trim() });
  }));
  $$(".taxonomy-delete-category").forEach((button) => button.addEventListener("click", () => {
    if (window.confirm(`删除分类“${button.dataset.category}”？`)) updateTaxonomy({ action: "delete_category", category: button.dataset.category });
  }));
  $$(".taxonomy-edit-type").forEach((button) => button.addEventListener("click", () => {
    const value = window.prompt("输入新的子分类名称", button.dataset.type);
    if (value && value.trim() && value.trim() !== button.dataset.type) updateTaxonomy({ action: "rename_object_type", category: button.dataset.category, object_type: button.dataset.type, new_object_type: value.trim() });
  }));
  $$(".taxonomy-move-type").forEach((button) => button.addEventListener("click", () => {
    const section = button.closest(".taxonomy-category");
    const rows = section ? $$(".taxonomy-type-row", section) : [];
    const row = button.closest(".taxonomy-type-row");
    const sourceIndex = row ? rows.indexOf(row) : -1;
    const destination = taxonomyKeyboardDestinationIndex(sourceIndex, button.dataset.taxonomyDirection, rows.length);
    if (sourceIndex >= 0 && destination !== sourceIndex) updateTaxonomy({ action: "reorder_object_type", category: button.dataset.category, object_type: button.dataset.type, target_index: destination });
  }));
  $$(".taxonomy-delete-type").forEach((button) => button.addEventListener("click", () => {
    if (window.confirm(`删除子分类“${button.dataset.type}”？`)) updateTaxonomy({ action: "delete_object_type", category: button.dataset.category, object_type: button.dataset.type });
  }));
  $$(".taxonomy-add-type").forEach((button) => button.addEventListener("click", () => {
    const input = $(`.taxonomy-new-type[data-category="${CSS.escape(button.dataset.category)}"]`);
    if (input?.value.trim()) updateTaxonomy({ action: "add_object_type", category: button.dataset.category, value: input.value.trim() });
  }));
}

async function updateTaxonomy(updates) {
  try {
    setStatus("正在保存分类选项…");
    const response = await fetch("/api/taxonomy", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(updates) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "分类选项保存失败");
    const action = String(updates.action || "");
    if (data.taxonomy) {
      state.library.taxonomy = data.taxonomy;
      applyTaxonomy(data.taxonomy);
    }
    if (action === "rename_object_type") {
      (state.library.assets || []).forEach((asset) => {
        if (asset.category === updates.category && asset.object_type === updates.object_type) {
          asset.object_type = updates.new_object_type;
          asset.subcategory = updates.new_object_type;
        }
      });
    }
    if (action === "rename_category") {
      // Category renames also update aliases and library scope on the server.
      // Refresh once for this less frequent operation; moves/additions stay local.
      await loadLibrary(false);
    } else {
      populateAssetFilters();
      updateStats();
    }
    renderTaxonomyModal();
    setStatus("分类选项已更新", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function openTaxonomyManager() {
  if (!$("#taxonomyModal")) document.body.insertAdjacentHTML("beforeend", taxonomyModalHtml());
  const modal = $("#taxonomyModal");
  modal.classList.remove("hidden");
  $("#taxonomyClose").onclick = () => {
    deactivateDialogFocus(modal);
    modal.classList.add("hidden");
    if (state.view === "assets") renderAssets();
  };
  modal.onkeydown = (event) => {
    if (event.key === "Escape") $("#taxonomyClose").click();
  };
  $("#addTaxonomyCategory").onclick = () => {
    const input = $("#newTaxonomyCategory");
    if (input.value.trim()) updateTaxonomy({ action: "add_category", value: input.value.trim() });
  };
  renderTaxonomyModal();
  activateDialogFocus(modal, "#newTaxonomyCategory");
}

function ensureImageViewer() {
  if ($("#imageViewer")) return;
  document.body.insertAdjacentHTML("beforeend", `<div id="imageViewer" class="image-viewer hidden" role="dialog" aria-modal="true" aria-labelledby="viewerCaption" tabindex="-1">
    <div class="viewer-toolbar">
      <div id="viewerCaption" class="viewer-caption" role="heading" aria-level="2"></div>
      <div class="viewer-controls">
        <button id="viewerZoomOut" type="button" aria-label="缩小" title="缩小">−</button>
        <output id="viewerScale">100%</output>
        <button id="viewerReset" type="button" aria-label="复位" title="复位">↺</button>
        <button id="viewerZoomIn" type="button" aria-label="放大" title="放大">＋</button>
        <button id="viewerClose" type="button" aria-label="关闭" title="关闭">×</button>
      </div>
    </div>
    <div id="viewerStage" class="viewer-stage"><img id="viewerImage" alt=""></div>
  </div>`);
  const stage = $("#viewerStage");
  const image = $("#viewerImage");
  stage.addEventListener("wheel", (event) => {
    event.preventDefault();
    setViewerScale(viewerState.scale * (event.deltaY < 0 ? 1.12 : 0.89));
  }, { passive: false });
  stage.addEventListener("click", (event) => { if (event.target === stage) closeImageViewer(); });
  image.addEventListener("pointerdown", (event) => {
    viewerState.dragging = true;
    viewerState.pointerX = event.clientX;
    viewerState.pointerY = event.clientY;
    image.classList.add("dragging");
    image.setPointerCapture(event.pointerId);
  });
  image.addEventListener("pointermove", (event) => {
    if (!viewerState.dragging) return;
    viewerState.x += event.clientX - viewerState.pointerX;
    viewerState.y += event.clientY - viewerState.pointerY;
    viewerState.pointerX = event.clientX;
    viewerState.pointerY = event.clientY;
    applyViewerTransform();
  });
  const stopDragging = () => { viewerState.dragging = false; image.classList.remove("dragging"); };
  image.addEventListener("pointerup", stopDragging);
  image.addEventListener("pointercancel", stopDragging);
  image.addEventListener("dblclick", resetImageViewer);
  $("#viewerZoomOut").addEventListener("click", () => setViewerScale(viewerState.scale / 1.25));
  $("#viewerZoomIn").addEventListener("click", () => setViewerScale(viewerState.scale * 1.25));
  $("#viewerReset").addEventListener("click", resetImageViewer);
  $("#viewerClose").addEventListener("click", closeImageViewer);
  document.addEventListener("keydown", (event) => {
    if ($("#imageViewer")?.classList.contains("hidden")) return;
    if (event.key === "Escape") closeImageViewer();
    if (event.key === "+" || event.key === "=") setViewerScale(viewerState.scale * 1.25);
    if (event.key === "-") setViewerScale(viewerState.scale / 1.25);
    if (event.key === "0") resetImageViewer();
  });
}

function applyViewerTransform() {
  const image = $("#viewerImage");
  if (!image) return;
  image.style.transform = `translate3d(${viewerState.x}px, ${viewerState.y}px, 0) scale(${viewerState.scale})`;
  $("#viewerScale").textContent = `${Math.round(viewerState.scale * 100)}%`;
}

function setViewerScale(value) {
  viewerState.scale = Math.min(5, Math.max(0.25, value));
  if (viewerState.scale <= 1) {
    viewerState.x = 0;
    viewerState.y = 0;
  }
  applyViewerTransform();
}

function resetImageViewer() {
  viewerState.scale = 1;
  viewerState.x = 0;
  viewerState.y = 0;
  applyViewerTransform();
}

function openImageViewer(asset) {
  ensureImageViewer();
  resetImageViewer();
  $("#viewerImage").src = asset.url;
  $("#viewerImage").alt = asset.subcategory || asset.category || "方案图片";
  $("#viewerCaption").textContent = `${asset.subcategory || asset.category || "方案图片"} · 第 ${asset.source_page || "?"} 页`;
  $("#imageViewer").classList.remove("hidden");
  document.body.classList.add("viewer-open");
  activateDialogFocus($("#imageViewer"), "#viewerClose");
}

function closeImageViewer() {
  const viewer = $("#imageViewer");
  if (!viewer) return;
  deactivateDialogFocus(viewer);
  viewer.classList.add("hidden");
  $("#viewerImage").src = "";
  document.body.classList.remove("viewer-open");
}

function assetDownloadFilename(asset) {
  const display = classificationView(asset);
  const extMatch = String(asset.filename || asset.url || "").match(/\.[a-z0-9]+$/i);
  const ext = extMatch ? extMatch[0] : ".png";
  const parts = [asset.style, display.category, display.object_type || display.subcategory, `p${asset.source_page || 0}`]
    .map((part) => String(part || "").replace(/[\\/:*?"<>|\s]+/g, "_").replace(/^_+|_+$/g, ""))
    .filter(Boolean);
  return `${parts.join("_") || asset.id || "asset"}${ext}`;
}

function assetCardHtml(asset) {
  const sourcePages = assetSourcePages(asset);
  const pending = isReviewPending(asset);
  const display = classificationView(asset);
  const disabled = asset.excluded && !pending;
  const exclusionNote = disabled && asset.classification_reason ? `<div class="asset-exclusion-reason" title="${escapeHtml(asset.classification_reason)}">${escapeHtml(asset.classification_reason)}</div>` : "";
  return `<article class="asset-card ${disabled ? "is-excluded" : ""} ${pending ? "is-review-pending" : ""}" data-asset-card="${asset.id}">
    <div class="asset-image" data-asset="${asset.id}" role="button" tabindex="0" aria-label="查看图片"><label class="asset-select-wrap" title="选择图片"><input class="asset-select" data-asset="${asset.id}" type="checkbox" ${state.selectedAssetIds.has(asset.id) ? "checked" : ""} ${disabled ? "disabled" : ""}><span></span></label><img src="${asset.url}" alt="${escapeHtml(display.category || "方案图片")}" loading="lazy"></div>
    <div class="asset-body"><div class="asset-top"><span class="asset-style">${escapeHtml(asset.style || "未指定")}</span><span class="asset-source">${escapeHtml(assetSourcePageLabel(asset))}</span>${pending ? `<span class="asset-review-badge">待保存</span>` : ""}</div>
      <div class="asset-taxonomy"><select class="asset-category" data-asset="${asset.id}" ${disabled ? "disabled" : ""}>${categoryOptions(display.category)}<option value="__exclude__">排除图片</option></select><select class="asset-object-type" data-asset="${asset.id}" ${disabled ? "disabled" : ""}>${objectTypeOptions(display.category || "待确认", display.object_type || "")}</select>${assetPageTypeMenu(display, "asset-page-type")}</div>
      <div class="asset-meta-row"><div class="asset-name" title="${escapeHtml(asset.source_name)}">${display.object_type ? `${escapeHtml(display.object_type)} · ` : display.subcategory ? `${escapeHtml(display.subcategory)} · ` : ""}${Math.round((display.category_confidence || 0) * 100)}% · ${escapeHtml(display.classification_source || "stored")}</div></div>
      ${exclusionNote}
      ${sourcePages.length > 1 ? `<details class="asset-source-pages"><summary>出现页面 · ${sourcePages.length}</summary><div>${sourcePages.map((page) => `<button class="asset-source-page-link" data-asset="${asset.id}" data-source-page="${page}" type="button">第 ${page} 页</button>`).join("")}</div></details>` : ""}
      <div class="asset-card-actions"><button class="asset-source-page-button" data-asset="${asset.id}" data-source-page="${sourcePages[0] || asset.source_page || ""}" type="button" title="在方案储存中查看原方案页">查看原方案页</button>${!disabled ? `<a class="asset-download-button" href="${asset.url}" download="${escapeHtml(assetDownloadFilename(asset))}" title="下载原图/透明 PNG">下载原图</a>` : ""}${pending ? `<button class="save-classification" data-asset="${asset.id}" type="button">保存分类</button>` : disabled ? `<button class="restore-button" data-asset="${asset.id}" type="button">恢复图片</button>` : `<button class="asset-delete-button" data-asset="${asset.id}" type="button" title="删除图片">删除</button>`}</div>
    </div>
  </article>`;
}

function renderPendingReviewPanel() {
  const panel = $("#assetReviewPanel");
  if (!panel) return;
  const assets = pendingReviewAssets();
  if (!assets.length) {
    panel.classList.add("hidden");
    panel.innerHTML = "";
    return;
  }
  const projectNames = new Map((state.library.projects || []).map((project) => [project.id, project.name]));
  const groups = new Map();
  assets.forEach((asset) => {
    const page = [...assetSourcePages(asset)][0] || asset.source_page || "?";
    const key = `${asset.project_id}:${page}`;
    if (!groups.has(key)) groups.set(key, { projectId: asset.project_id, page, items: [] });
    groups.get(key).items.push(asset);
  });
  panel.classList.remove("hidden");
  panel.innerHTML = `<div class="asset-review-heading"><div><span class="section-kicker">待确认识别</span><h4>新识别页面</h4><p>先修改图片分类，确认后点击保存，才会进入正式资料库。</p></div><button id="saveAllClassifications" class="primary-button compact-button" type="button">保存全部分类</button></div><div class="asset-review-groups">${[...groups.values()].map((group) => `<section class="asset-review-group"><div class="asset-group-heading"><h4>${escapeHtml(projectNames.get(group.projectId) || "未知项目")} · 第 ${group.page} 页</h4><span>${group.items.length}</span></div><div class="asset-grid">${group.items.map(assetCardHtml).join("")}</div></section>`).join("")}</div>`;
  $("#saveAllClassifications")?.addEventListener("click", () => savePendingClassifications());
}

async function savePendingClassifications(assetIds = []) {
  const button = $("#saveAllClassifications");
  if (button) button.disabled = true;
  try {
    const response = await fetch("/api/assets/save-classification", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ asset_ids: assetIds }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "保存分类失败");
    await loadLibrary(false);
    renderAssets();
    setStatus(`已保存 ${data.count || 0} 张图片的分类`, "success");
  } catch (error) {
    setStatus(error.message, "error");
    if (button) button.disabled = false;
  }
}

function bindAssetCards(root = document) {
  $$(".asset-category", root).forEach((select) => select.addEventListener("change", () => {
    if (select.value === "__exclude__") {
      updateAsset(select.dataset.asset, { excluded: true, category: "待确认" });
      return;
    }
    const objectSelect = select.closest(".asset-card")?.querySelector(`.asset-object-type[data-asset="${CSS.escape(select.dataset.asset)}"]`);
    if (objectSelect) {
      objectSelect.innerHTML = objectTypeOptions(select.value, "");
      objectSelect.value = "";
    }
    updateAsset(select.dataset.asset, { category: select.value, object_type: "" });
  }));
  $$(".asset-object-type", root).forEach((select) => select.addEventListener("change", () => updateAsset(select.dataset.asset, { object_type: select.value })));
  $$(".asset-page-type", root).forEach((input) => input.addEventListener("change", () => {
    const pageTypes = $$(".asset-page-type").filter((item) => item.dataset.asset === input.dataset.asset && item.checked).map((item) => item.value);
    updateAsset(input.dataset.asset, { page_types: pageTypes });
  }));
  $$(".save-classification", root).forEach((button) => button.addEventListener("click", () => savePendingClassifications([button.dataset.asset])));
  $$(".restore-button", root).forEach((button) => button.addEventListener("click", () => updateAsset(button.dataset.asset, { excluded: false, category: "待确认" })));
  $$(".asset-source-page-button, .asset-source-page-link", root).forEach((button) => button.addEventListener("click", () => openAssetSourcePage(button.dataset.asset, button.dataset.sourcePage)));
  $$(".asset-delete-button", root).forEach((button) => button.addEventListener("click", (event) => {
    event.stopPropagation();
    if (window.confirm("将这张图片移到已排除列表，是否继续？")) updateAsset(button.dataset.asset, { excluded: true, category: "待确认" });
  }));
  $$(".asset-select", root).forEach((checkbox) => {
    checkbox.addEventListener("click", (event) => event.stopPropagation());
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) state.selectedAssetIds.add(checkbox.dataset.asset);
      else state.selectedAssetIds.delete(checkbox.dataset.asset);
      updateBulkToolbar();
    });
  });
  $$(".asset-image", root).forEach((target) => {
    const open = () => {
      const asset = state.library.assets.find((item) => item.id === target.dataset.asset);
      if (asset) openImageViewer(asset);
    };
    target.addEventListener("click", open);
    target.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
  });
}

function renderAssets() {
  updateAssetTabCounts();
  renderPendingReviewPanel();
  const target = $("#assetGrid");
  const assets = filteredAssets();
  const summary = $("#assetResultSummary");
  if (!assets.length) {
    summary.textContent = "0 张图片";
    const emptyHint = state.assetTab === "classified"
      ? "还没有已分类入库的图片，请先在「待确认」中完成分类。"
      : state.assetTab === "excluded"
        ? "隔离区当前为空，自动拦截的碎片或手动删除的图片会出现在这里。"
        : "没有符合条件的待确认图片。";
    target.innerHTML = `<div class="empty-state compact"><div class="empty-icon">□</div><h4>没有符合条件的图片</h4><p>${emptyHint}</p></div>`;
    bindAssetCards();
    updateBulkToolbar();
    return;
  }
  const projectIds = new Set(assets.map((asset) => asset.project_id));
  const groupByProject = state.assetTab !== "classified" && $("#projectFilter").value === "all" && projectIds.size > 1;
  const groups = new Map();
  assets.forEach((asset) => {
    const key = groupByProject ? asset.project_id : (asset.category || "待确认");
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(asset);
  });
  const projectNames = new Map((state.library.projects || []).map((project) => [project.id, project.name]));
  const orderedGroups = [...groups.entries()].sort(([left], [right]) => {
    if (groupByProject) return (projectNames.get(left) || "").localeCompare(projectNames.get(right) || "", "zh-CN");
    return (CATEGORIES.indexOf(left) === -1 ? 999 : CATEGORIES.indexOf(left)) - (CATEGORIES.indexOf(right) === -1 ? 999 : CATEGORIES.indexOf(right));
  });
  summary.textContent = `${assets.length} 张图片 · ${orderedGroups.length} 个分组`;
  target.innerHTML = orderedGroups.map(([key, items]) => `<section class="asset-group"><div class="asset-group-heading"><h4>${escapeHtml(groupByProject ? (projectNames.get(key) || "未知项目") : key)}</h4><span>${items.length}</span></div><div class="asset-grid">${items.map(assetCardHtml).join("")}</div></section>`).join("");
  bindAssetCards();
  updateBulkToolbar();
}

function selectableVisibleAssets() {
  return filteredAssets().filter((asset) => !asset.excluded);
}

function updateBulkToolbar() {
  const visible = selectableVisibleAssets();
  const selected = visible.filter((asset) => state.selectedAssetIds.has(asset.id));
  const selectAll = $("#selectVisibleAssets");
  const count = $("#selectedAssetCount");
  const button = $("#bulkDeleteButton");
  if (!selectAll || !count || !button) return;
  selectAll.checked = visible.length > 0 && selected.length === visible.length;
  selectAll.indeterminate = selected.length > 0 && selected.length < visible.length;
  count.textContent = selected.length ? `已选择 ${selected.length} 张` : "未选择";
  button.disabled = selected.length === 0;
}

async function deleteSelectedAssets() {
  const ids = selectableVisibleAssets().filter((asset) => state.selectedAssetIds.has(asset.id)).map((asset) => asset.id);
  if (!ids.length || !window.confirm(`将 ${ids.length} 张图片移到已排除列表，是否继续？`)) return;
  try {
    const response = await fetch("/api/assets/bulk-delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ asset_ids: ids }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "批量删除失败");
    ids.forEach((id) => state.selectedAssetIds.delete(id));
    await loadLibrary(false);
    renderAssets();
    setStatus(`已移除 ${data.count} 张图片，可在“已排除”中恢复`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function renderStyles() {
  const target = $("#styleList");
  const projects = state.library.projects || [];
  const projectsById = new Map(projects.map((project) => [project.id, project]));
  const grouped = new Map();
  projects.forEach((project) => {
    const key = project.style || "未指定风格";
    if (!grouped.has(key)) grouped.set(key, { projects: 0, slides: 0, assets: 0, colors: [], references: [] });
    const item = grouped.get(key);
    item.projects += 1;
    item.slides += project.slide_count || 0;
    item.assets += project.asset_count || 0;
    (project.style_profile?.colors || []).forEach((color) => { if (!item.colors.includes(color)) item.colors.push(color); });
  });
  (state.library.assets || []).forEach((asset) => {
    if (!isStyleReferenceAsset(asset) || asset.excluded) return;
    const project = projectsById.get(asset.project_id);
    if (!project || !Boolean(project.assets_saved ?? projectStorageMode(project) === "assets")) return;
    const style = project?.style || "未指定风格";
    if (!grouped.has(style)) grouped.set(style, { projects: 0, slides: 0, assets: 0, colors: [], references: [] });
    grouped.get(style).references.push(asset);
  });
  if (!grouped.size) {
    target.innerHTML = `<div class="empty-state compact"><div class="empty-icon">○</div><h4>还没有风格档案</h4></div>`;
    return;
  }
  target.innerHTML = Array.from(grouped.entries()).sort(([left], [right]) => left.localeCompare(right, "zh-CN")).map(([style, item]) => `<article class="style-card"><div class="style-card-head"><div><span class="section-kicker">STYLE PROFILE</span><h4>${escapeHtml(style)}</h4></div><div class="palette">${(item.colors.length ? item.colors : ["#e9e3da", "#c9beb1", "#5d5851"]).slice(0, 6).map((color) => `<span style="background:${color}" title="${color}"></span>`).join("")}</div></div><div class="style-metrics"><span>${item.projects} 份方案</span><span>${item.slides} 个页面</span><span>${item.assets} 张资料图</span><span>${item.references.length} 张效果图</span></div><div class="style-reference-heading"><span>空间效果图</span><strong>${item.references.length}</strong></div>${item.references.length ? `<div class="style-reference-grid">${item.references.map((asset) => { const project = projectsById.get(asset.project_id); return `<button class="style-reference" type="button" data-style-reference="${asset.id}" title="查看${escapeHtml(project?.name || "来源方案")}第 ${asset.source_page || "?"} 页"><img src="${asset.url}" alt="${escapeHtml(style)}空间效果图" loading="lazy"><span>${escapeHtml(project?.name || asset.source_name || "来源方案")} · 第 ${asset.source_page || "?"} 页</span></button>`; }).join("")}</div>` : `<div class="style-reference-empty">暂无空间效果图</div>`}</article>`).join("");
  $$("[data-style-reference]").forEach((button) => button.addEventListener("click", () => {
    const asset = state.library.assets.find((item) => item.id === button.dataset.styleReference);
    if (asset) openImageViewer(asset);
  }));
}

function refreshAssetCard(assetId) {
  const current = document.querySelector(`[data-asset-card="${CSS.escape(String(assetId))}"]`);
  const asset = state.library.assets.find((item) => item.id === assetId);
  if (!current || !asset) return false;
  const fragment = document.createRange().createContextualFragment(assetCardHtml(asset));
  const replacement = fragment.firstElementChild;
  if (!replacement) return false;
  current.replaceWith(replacement);
  bindAssetCards(replacement);
  return true;
}

function pendingClassificationComplete(asset) {
  const display = classificationView(asset);
  return Boolean(
    display
    && display.category
    && display.category !== "待确认"
    && String(display.object_type || "").trim()
  );
}

async function updateAsset(assetId, updates) {
  const asset = state.library.assets.find((item) => item.id === assetId);
  const previous = asset ? { ...asset } : null;
  const activeElement = document.activeElement;
  const activeAssetId = activeElement?.dataset?.asset === assetId ? assetId : "";
  const scrollTop = window.scrollY;
  try {
    if (updates.excluded) state.selectedAssetIds.delete(assetId);
    setStatus("正在保存分类…");
    const response = await fetch(`/api/assets/${assetId}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(updates) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "保存失败");
    if (asset && data.asset) {
      Object.assign(asset, data.asset);
    } else if (!data.asset) {
      throw new Error("服务器没有返回更新后的图片");
    }
    updateStats();
    const localOnlyUpdate = !updates.category && !updates.excluded;
    const isPendingCard = isReviewPending(asset);
    const keepPendingPosition = isPendingCard && !pendingClassificationComplete(asset);
    const keepCardInPlace = keepPendingPosition || (!isPendingCard && localOnlyUpdate);
    if (!keepCardInPlace || !refreshAssetCard(assetId)) {
      renderAssets();
      window.scrollTo({ top: scrollTop, behavior: "auto" });
    }
    if (activeAssetId) {
      const next = document.querySelector(`.asset-category[data-asset="${CSS.escape(activeAssetId)}"], .asset-object-type[data-asset="${CSS.escape(activeAssetId)}"]`);
      next?.focus({ preventScroll: true });
    }
    setStatus(data.asset?.review_state === "pending" ? "待保存分类已更新" : updates.excluded ? "图片已移到排除列表" : isStyleReferenceAsset(data.asset) ? "空间效果图已归入风格档案" : "分类已保存", "success");
  } catch (error) {
    if (asset && previous) Object.assign(asset, previous);
    setStatus(error.message, "error");
  }
}

async function loadLibrary(render = true) {
  const [libraryResponse, recognitionResponse, compositionResponse] = await Promise.all([
    fetch("/api/library", { cache: "no-store" }),
    fetch("/api/recognition/status", { cache: "no-store" }),
    fetch("/api/composition", { cache: "no-store" }),
  ]);
  state.library = await libraryResponse.json();
  applyTaxonomy(state.library.taxonomy);
  applyPageTypes(state.library.page_types);
  rebuildCompositionAssetIndex();
  state.recognition = await recognitionResponse.json();
  const composition = await compositionResponse.json();
  state.compositionTemplateProjectId = composition.template_project_id || "";
  state.compositionPages = Array.isArray(composition.pages) ? composition.pages : [];
  state.compositionConfirmed = false;
  state.compositionPreviewBusy = false;
  populateAssetFilters();
  updateStats();
  if (render) {
    if (state.view === "overview") renderProjects();
    else if (state.view === "assets") renderAssets();
    else if (state.view === "styles") renderStyles();
    else if (state.view === "composition") renderComposition();
  }
}

function setRecognitionProgress(job) {
  const panel = $("#recognitionProgress");
  if (!panel) return;
  panel.classList.remove("hidden");
  const total = job.total || 0;
  const completed = job.completed || 0;
  $("#recognitionProgressBar").style.width = `${total ? Math.round(completed / total * 100) : 0}%`;
  $("#recognitionProgressText").textContent = `本批 ${completed}/${total} · 排除 ${job.excluded || 0} · 错误 ${job.errors || 0}`;
  if ($("#localRecognize")) $("#localRecognize").disabled = true;
  if ($("#cloudRecognize")) $("#cloudRecognize").disabled = true;
  if ($("#pauseRecognition")) $("#pauseRecognition").disabled = Boolean(job.pause_requested);
}

async function startRecognition(provider) {
  const projectId = state.activeProjectId;
  if (!projectId) return;
  const project = state.library.projects.find((item) => item.id === projectId);
  const inventory = project ? projectRecognitionInventory(project) : { total: 0, pending: 0 };
  const available = state.recognitionPendingOnly ? inventory.pending : inventory.total;
  if (!available) {
    setStatus(state.recognitionPendingOnly ? "没有待确认图片" : "这个方案没有可识别的图片", "error");
    return;
  }
  const body = { pending_only: state.recognitionPendingOnly };
  if (provider === "cloud") {
    body.provider = $("#cloudProvider").value;
    body.model = $("#cloudModel").value.trim();
    body.api_key = $("#cloudApiKey").value.trim();
    const configured = state.recognition.cloud?.configured?.[body.provider];
    if (!body.api_key && !configured) {
      setStatus("请填写云端 API Key", "error");
      $("#cloudApiKey").focus();
      return;
    }
  } else if (!window.confirm(`本地识别将处理本批 ${Math.min(state.recognitionBatchSize, available)} 张${state.recognitionPendingOnly ? "待确认" : "可用"}图片，并以 4bit 安全模式运行。是否开始？`)) {
    return;
  }
  try {
    $("#localRecognize").disabled = true;
    $("#cloudRecognize").disabled = true;
    setStatus(provider === "local" ? "正在启动本地安全模式" : "正在连接云端");
    const response = await fetch(`/api/projects/${projectId}/recognize/${provider}?limit=${state.recognitionBatchSize}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "无法启动识别任务");
    state.activeJobId = data.job_id;
    setRecognitionProgress({ total: data.total || 0, completed: 0, excluded: 0, errors: 0, status: "queued" });
    pollRecognition(data.job_id, projectId);
  } catch (error) {
    $("#localRecognize").disabled = !state.recognition.local?.available;
    $("#cloudRecognize").disabled = false;
    setStatus(error.message, "error");
  }
}

async function pollRecognition(jobId, projectId) {
  if (state.activeJobId !== jobId) return;
  try {
    const response = await fetch(`/api/jobs/${jobId}`, { cache: "no-store" });
    const job = await response.json();
    if (!response.ok) throw new Error(job.error || "读取识别进度失败");
    setRecognitionProgress(job);
    if (job.status === "failed") throw new Error(job.error || "识别任务失败");
    if (job.status === "paused") {
      await loadLibrary(false);
      state.activeJobId = jobId;
      openProject(projectId);
      setStatus(`识别已暂停：本批完成 ${job.completed || 0}/${job.total || 0} 张`, "success");
      return;
    }
    if (["completed", "cancelled"].includes(job.status)) {
      state.activeJobId = null;
      await loadLibrary(false);
      openProject(projectId);
      const tokenText = job.input_tokens ? `，云端 token ${job.input_tokens + (job.output_tokens || 0)}` : "";
      setStatus(job.status === "completed" ? `识别完成：${job.completed} 张${tokenText}` : `识别已取消：完成 ${job.completed} 张`, job.errors ? "error" : "success");
      return;
    }
    setStatus(`${job.provider === "cloud" ? "云端" : "本地"}识别：${job.completed || 0}/${job.total || 0}`);
    setTimeout(() => pollRecognition(jobId, projectId), 1000);
  } catch (error) {
    state.activeJobId = null;
    setStatus(error.message, "error");
    if ($("#localRecognize")) $("#localRecognize").disabled = !state.recognition.local?.available;
    if ($("#cloudRecognize")) $("#cloudRecognize").disabled = false;
  }
}

async function pauseRecognition() {
  if (!state.activeJobId) return;
  try {
    const button = $("#pauseRecognition");
    if (button) button.disabled = true;
    const response = await fetch(`/api/jobs/${state.activeJobId}/pause`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "暂停失败");
    setStatus("正在暂停，当前图片处理完成后会释放本地模型");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function resumeRecognition() {
  if (!state.activeJobId) return;
  try {
    const button = $("#resumeRecognition");
    if (button) button.disabled = true;
    const response = await fetch(`/api/jobs/${state.activeJobId}/resume`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "继续失败");
    await loadLibrary(false);
    state.activeJobId = data.job_id;
    openProject(state.activeProjectId);
    setStatus("正在继续本批剩余图片");
  } catch (error) {
    setStatus(error.message, "error");
    if ($("#resumeRecognition")) $("#resumeRecognition").disabled = false;
  }
}

async function resetRecognition() {
  const projectId = state.activeProjectId;
  if (!projectId || !window.confirm("将这个方案的图片分类恢复为待确认，是否继续？")) return;
  try {
    const response = await fetch(`/api/projects/${projectId}/recognition/reset`, { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "重置失败");
    await loadLibrary(false);
    openProject(projectId);
    setStatus("分类已重置为待确认", "success");
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function uploadFile() {
  if (!state.selectedFile) return;
  const button = $("#uploadButton");
  button.disabled = true;
  button.textContent = "正在储存…";
  setStatus("正在保存原文件并提取页面与图片");
  const form = new FormData();
  form.append("file", state.selectedFile);
  form.append("style", $("#styleInput").value.trim() || "未指定风格");
  try {
    const response = await fetch("/api/upload", { method: "POST", body: form });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "储存失败");
    await loadLibrary(false);
    state.selectedFile = null;
    $("#fileInput").value = "";
    $("#selectedFile").classList.add("hidden");
    openProject(data.project.id);
    setStatus(`方案已储存：${data.project.slide_count} 个页面，${data.project.total_asset_count || data.project.asset_count} 张图片`, "success");
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    button.disabled = !state.selectedFile;
    button.textContent = "储存方案";
  }
}

function selectFile(file) {
  if (!file) return;
  state.selectedFile = file;
  $("#selectedFile").textContent = `${file.name} · ${(file.size / 1024 / 1024).toFixed(1)} MB`;
  $("#selectedFile").classList.remove("hidden");
  $("#uploadButton").disabled = false;
  setStatus("");
}

function switchView(view) {
  state.view = view;
  state.activeProjectId = null;
  document.body.classList.remove("project-active");
  const titles = { overview: "方案储存", assets: "图片资料库", styles: "风格档案", composition: "方案制作" };
  $("#viewTitle").textContent = titles[view];
  $("#overviewView").classList.toggle("hidden", view !== "overview");
  $("#assetsView").classList.toggle("hidden", view !== "assets");
  $("#stylesView").classList.toggle("hidden", view !== "styles");
  $("#compositionView").classList.toggle("hidden", view !== "composition");
  $$(".nav-item").forEach((item) => {
    const active = item.dataset.view === view;
    item.classList.toggle("active", active);
    if (active) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  if (view === "overview") renderProjects();
  if (view === "assets") renderAssets();
  if (view === "styles") renderStyles();
  if (view === "composition") {
    renderComposition();
    if (state.compositionPages.some((page) => Number(page.slide_number) > 0 && !page.preview_url)) requestCompositionPreview();
  }
}

$("#fileInput").addEventListener("change", (event) => selectFile(event.target.files[0]));
$("#uploadButton").addEventListener("click", uploadFile);
$("#refreshButton").addEventListener("click", () => loadLibrary());
$("#pendingPageTask").addEventListener("click", openPendingPageGroups);
$("#assetSearch").addEventListener("input", debounceAction(renderAssets));
$("#categoryFilter").addEventListener("change", () => {
  if ($("#categoryFilter").value === "__excluded__") {
    state.assetTab = "excluded";
  } else if (state.assetTab === "excluded") {
    state.assetTab = "classified";
  }
  populateObjectTypeFilter(true);
  renderAssets();
});
$("#objectTypeFilter")?.addEventListener("change", renderAssets);
$$("[data-asset-tab]").forEach((tab) => tab.addEventListener("click", () => setAssetTab(tab.dataset.assetTab)));
$("#pageTypeFilter").addEventListener("change", renderAssets);
$("#styleFilter").addEventListener("change", () => { populateAssetFilters(); renderAssets(); });
$("#projectFilter").addEventListener("change", renderAssets);
$("#selectVisibleAssets").addEventListener("change", (event) => {
  selectableVisibleAssets().forEach((asset) => {
    if (event.target.checked) state.selectedAssetIds.add(asset.id);
    else state.selectedAssetIds.delete(asset.id);
  });
  renderAssets();
});
$("#bulkDeleteButton").addEventListener("click", deleteSelectedAssets);
$("#manageTaxonomyButton").addEventListener("click", openTaxonomyManager);
$("#styleBackToAssets").addEventListener("click", () => switchView("assets"));
$("#addCompositionPage").addEventListener("click", addCompositionPage);
$("#exportCompositionPpt").addEventListener("click", exportCompositionPpt);
$("#dropZone").addEventListener("dragover", (event) => { event.preventDefault(); $("#dropZone").classList.add("dragging"); });
$("#dropZone").addEventListener("dragleave", () => $("#dropZone").classList.remove("dragging"));
$("#dropZone").addEventListener("drop", (event) => { event.preventDefault(); $("#dropZone").classList.remove("dragging"); selectFile(event.dataTransfer.files[0]); });
$$(".nav-item").forEach((item) => item.addEventListener("click", () => switchView(item.dataset.view)));
loadLibrary().then(() => {
  const projectId = new URLSearchParams(window.location.search).get("project");
  if (projectId) openProject(projectId);
}).catch(() => setStatus("无法连接 Mur Design 本地服务", "error"));
