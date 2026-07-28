# Mur Design｜80 UI/UX 与设计系统

## 当前阶段

实施阶段。00 已明确允许在 UI/UX 范围内修复，并要求 TDD 验证。

## 目标

审查现有网页界面、交互一致性、可访问性、视觉层级和设计系统边界，形成可交接的事实记录；本阶段不修改业务规则、页面分类记忆、正式数据或界面代码。

## 范围

- `web/index.html`
- `web/app.js`
- `web/app.css`
- 与 UI 行为直接相关的现有测试/文档，只读核对

## 明确边界

- 不修改 `workspace_data`、`library.json`、输出文件、缓存或正式数据。
- 不改变业务规则、页面分类记忆、识别结果和数据持久化语义。
- 不新增第三方依赖，不提交、不合并、不迁移分支。
- 只修改 UI/UX 语义、键盘可达性、焦点管理、异步状态语义和动效规则。

## 阶段状态

- [x] 阅读 `AGENTS.md`、`handoff.md`、根计划/发现/进度记录与治理文档。
- [x] 阅读现有 `web/index.html`、`web/app.js`、`web/app.css` 的结构与交互入口。
- [x] 获取官方 Web Interface Guidelines 文本并完成初步对照。
- [x] 建立本任务 scoped planning 记录。
- [x] 收到 00 指令，确认后续审查与实施范围。
- [x] RED：新增 UI 可访问性回归测试并确认失败。
- [x] GREEN：实现最小修复并通过新增测试。
- [x] 回归：Python/Node、浏览器与可访问性核对，完成边界审计。

## 风险与错误

| 项目 | 影响 | 处理 |
| --- | --- | --- |
| planning session catch-up 脚本在当前 Python 环境启动时因 codec 源码含 null bytes 失败 | 无法使用脚本自动恢复旧会话上下文 | 已改为手动读取仓库交接与 planning 记录；未重复执行同一失败命令 |
| 仓库文档默认 PowerShell 编码显示为乱码 | 可能误读中文内容 | 使用 `Get-Content -Encoding utf8` 重新读取；未改动原文件 |

## 下一步

已完成 RED/GREEN、完整回归和浏览器验证；00 已复核并准备合并，截图接口限制已记录。
