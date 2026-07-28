# Mur Design｜40 模板学习与版式结构

## 目标

在不修改正式 `workspace_data`、不破坏原模板结构的前提下，接管模板导入/学习、页面结构、槽位语义、层级、比例、锚点、透视元数据、组合槽和模板兼容范围；本轮仅完成状态盘点，等待 `00` 指令后再实施。

## 阶段

- [x] 阅读项目交接、计划、发现、进度记录与任务治理规则
- [x] 定位模板提取、槽位推断、透视元数据、组合规范化和相关测试
- [x] 记录当前边界、风险与验证入口
- [x] 根据 `00` 指令制定实现级最小闭环范围
- [x] TDD RED：新增 PPT/PDF 版式、画布比例、页选择和重复学习边界测试
- [x] TDD GREEN：实现最小兼容修复，不改正式数据或新增依赖
- [x] 运行目标/完整 Python/Node 回归、编译、diff 与正式数据边界审计

## 当前边界

- 负责：模板导入与学习、页面结构、槽位语义、层级、比例、锚点、透视元数据、组合槽、模板兼容。
- 不负责：素材图库分类、识别模型策略、最终 PPT 交付导出。
- 保护：`workspace_data` 正式数据、`generated`/`migrations`、`infra`/`deploy`/`config/secrets`；不提交、不合并、不改 `main`。

## 风险

- `session-catchup.py` 在本机 Python 初始化时报 `source code string cannot contain null bytes`，本轮改为直接读取持久记录恢复上下文。
- `handoff.md` 等记录在 PowerShell 默认编码下显示乱码；分析以 UTF-8 定位结果和代码事实为准，后续需避免写入错误编码。
- 次卧等页面的地面槽位可能被模板学习或源素材语义污染，导致床类组合进入地面位置。
- 旋转组合槽依赖原始组变换，按普通矩形 `contain` 替换会产生方向/裁切错误；无兼容替代图时应保留模板原图。
- 当前透视元数据描述已有模板证据，但尚无真实四点透视变换或完整页面锚点模型。

## Errors Encountered

| Error | Attempt | Resolution |
| --- | ---: | --- |
| 空白 PDF 没有图片槽，测试访问 `depth_order[0]` 抛 `IndexError` | 1 | 改用 reportlab 生成含嵌入图片的两页 PDF 夹具 |
| PDF 图片槽缺少 `aspect_ratio` | 2 | 保留为预期 RED，待 GREEN 在 PDF 提取器补齐版式字段 |
| 重复学习后旧 profile 仍为 `[1, 2]` 而非最新 `[2, 3]` | 1 | 保留为预期 RED，待 GREEN 裁剪模板 profile |

## 验证入口

- `server.py`：模板形状遍历、槽位记录/语义推断、透视元数据、模板提取、组合规范化与相关 API。
- `test_template_composition.py`：模板提取、槽位匹配、组合与透视元数据回归。
- `test_composition_export_ui.js`：组合预览/导出界面回归；本任务不负责最终交付导出。
