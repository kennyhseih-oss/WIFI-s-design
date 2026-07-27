# Mur Design 三页模板学习与 PPT 测试

## 目标

让 Mur Design 自己从当前已保存方案中选择 3 个已人工分类、版式结构明确的原方案页，把图片位置、比例、层级和分类槽位写入内部模板学习数据；再由 Mur Design 自己从当前图片资料库调用匹配素材，生成 3 页可编辑 PPT，并完成渲染核验。

## 阶段

- [x] 盘点 Mur Design 的模板学习结构、方案制作和生成接口
- [x] 修复 Mur Design 仅学习选中页及分类槽位记录
- [x] 增加 Mur Design 自己的 PPT 生成接口和按钮
- [x] 选择并学习 3 张模板页
- [x] 配置 3 页方案制作内容并由 Mur Design 生成 PPT
- [x] 渲染、逐页视觉检查和结构检查
- [x] 交付并记录耗时、结果和问题

## 约束

- 只测试 3 张模板和 3 页输出，不启动新图片识别。
- 人工保存分类优先，测试不得覆盖已有图片分类。
- 模板学习记录图片框的位置、宽高比例、层级和一级/子类别槽位。
- 氛围底图保持在最后图层；普通图片不得随意拉伸变形。
- 原始 PPT 保留不动，最终输出为新文件。
- 禁止在 Mur Design 之外另做一份仿制 PPT；外部 PPT 工具只用于渲染和 QA。
- 临时渲染和中间文件写入 `I:\Codex镜像\codex临时文件`。

## 错误记录

| 错误 | 尝试 | 处理 |
| --- | ---: | --- |
| PowerPoint COM 设置 `Application.Visible = false` 返回 `E_FAIL` | 1 | 移除该赋值；PowerPoint 后台 COM 实例不需要主动设置 Visible |
| 后台 PowerPoint 跨演示文稿 `Copy/Paste` 返回 `RPC_E_SERVERFAULT` | 2 | 改用 `Slides.InsertFromFile` 直接插入指定模板页，绕开剪贴板 |
| `InsertFromFile` 后关闭只读源 COM 句柄返回 `E_FAIL` | 3 | 关闭/退出改为容错清理；保存失败仍由输出文件和返回码单独判断 |
| `presentation-skill` 渲染器找不到 `soffice` | 1 | 本机未安装 LibreOffice；改用已安装 PowerPoint 的只读 `Slide.Export` 渲染到 I 盘 |
| `git diff --stat` 无法运行 | 1 | 当前项目目录不是 Git 仓库；不把 Git 状态作为本次恢复依据，改用规划记录、文件时间和测试结果核验 |
| 查找原方案预览时命令返回状态 1 | 1 | 预览文件实际存在；非零状态来自本机没有活动的 PowerPoint 进程，后续不把进程缺席当成预览失败 |
| PowerShell 资料库查询出现 `An empty pipe element is not allowed` | 1 | 查询语句的内联管道语法错误；下一次拆成中间数组后再格式化，不重复原命令 |
| 模板重学摘要命令再次出现空管道语法错误 | 1 | PowerShell 在 `foreach {}` 后不能直接接管道；请求尚未执行。改为先写入 `$rows` 数组，再输出，避免重复同一写法 |
| 去重单成员组合回退首次实现后测试仍返回 `None` | 1 | 新分支已确认存在且缩进正确；下一步检查 `asset_source_pages` 对测试/真实去重元数据的读取条件，不能继续猜测修改 |
| 并行最终核验摘要因空错误日志触发 `GetByteCount(null)` | 1 | Mur Design 错误日志为空是正常状态；摘要脚本未先转为空字符串。改为显式 `if ($null -eq $err) { $err='' }` 后重新运行全部核验，不沿用未完整回传的结果 |
| `slides_test.py` 首次运行因 Windows GBK 解码 artifact-tool 输出失败 | 1 | 错误发生在检查器子进程文本解码，不是 PPT 解析；下一次设置 `PYTHONUTF8=1` 和 `PYTHONIOENCODING=utf-8` 重跑，并把 ZIP/PPTX 结构检查拆开 |
| `slides_test.py` UTF-8 重跑暴露 artifact-tool 路径解析错误 | 2 | 编码问题已解决；检查器错误地在项目目录下寻找 `.cache`，而实际依赖在用户目录。查明其环境变量后做最后一次工具修复尝试 |
| 自定义结构检查顶层计数断言为 28≠32 | 1 | ZIP、3 页、占位符检查均已通过；计数只遍历了顶层形状，遗漏组合内 4 个已替换图片。改为递归遍历组合形状后重跑 |
| 记录最终几何核验时补丁上下文不匹配 | 1 | 仅规划记录写入失败，代码和 PPT 未受影响；读取文件尾部后按实际内容追加 |
| 交付副本重开检查使用了未展开的 `${py}` | 1 | 文件复制和 SHA-256 校验已成功且哈希一致；仅重开命令变量插值错误。使用明确的 bundled Python 路径单独重开检查 |
