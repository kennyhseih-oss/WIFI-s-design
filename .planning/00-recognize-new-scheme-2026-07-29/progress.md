# Progress

## Final verification (2026-07-29)

- Browser opened `http://127.0.0.1:8765/` in a fresh tab. Initial counters were `0` while data loaded; after a bounded wait the page showed 2 projects and the A332 project card.
- Opened A332 by its unique visible button. The detail DOM showed the `原方案页面` heading followed by one `识别页面类型` button.
- Targeted check returned `recognizeCount=1`, `recognizeVisible=true`, `recognizeEnabled=true`.
- The recognition button was not clicked. Browser tab cleanup completed with no kept tabs.
- One parallel Python verification attempt failed during interpreter startup (`init_fs_encoding`, null-byte source error) before any test ran; no project or data mutation was observed.
- Re-ran with the bundled runtimes: `test_recognition_pipeline.py` 32/32 OK, `test_page_naming_ui.js` passed, `node --check web/app.js` passed, and `server.py` compiled.
- Health check returned 200; `workspace_data/library.json` SHA-256 remained `9DBEE02642E5EA8DB893BF52175063239F35F7EF725E59A2F9DFEFF02D7192DC`; service PID 22424 remained active.

## 2026-07-29

- 已接收 Task 20 路由：`route-20-00-20260729-002`。
- 用户目标：先识别新方案，识别后由用户自行检查和修改。
- 已建立 00 跨任务计划；下一步确认正式资料库中的新项目状态。
- 已确认目标项目并排除误选的 HWCD 项目。
- 已向 10 和 20 发出目标项目协调指令，暂不执行正式写入。
- 首次只读详情读取因 PowerShell 语句拼接错误失败，未触碰资料库；将改用分步读取。
- Task 10 已完成只读前置核对；识别被储存用途选择阻塞，未写正式数据。
- 用户澄清后，页面识别与图片储存已分开处理；已确认 A332 页面类型已经在导入时预填，下一步只统计待确认页面并交给用户检查。
- 已完成 67 页页面类型统计；57 页待确认，未调用图片素材识别或正式写入。
- 已要求 20 评估现有页面规则能否对已导入项目进行只读再识别。
- 20 已完成只读路径确认并收尾：现有系统没有已导入项目的页面识别 dry-run；未匹配页面必须保持待确认。
- A332 当前可交付给用户检查：已有 10 页分类，57 页待确认；没有触碰图片储存或正式分类记忆。
- Task 20 已提交 `651d1b3` 请求主线集成；首次差异命令哈希拼写错误，未产生代码或数据变化。
- 重启前发现正式资料库哈希为 `9DBEE02642E5EA8DB893BF52175063239F35F7EF725E59A2F9DFEFF02D7192DC`，与历史 `93B2…` 不同；服务仍运行，尚未停止或写入。
- 已完成哈希差异调查，确认是用户对 A332 储存用途的正式操作，不是本次代码或服务重启造成；页面分类字段无变化，可以继续重启。
- Task 20 已合入 `main@0d62d55`，目标测试与语法检查通过。
- 第一次重启脚本等待 20 次仍未得到健康结果，未继续重复启动；当前进入启动诊断。
- 诊断确认新进程 PID 22424 从主工作区运行，健康 200，静态脚本包含 `recognizePageNames`；中文响应匹配误报，准备做 DOM 冒烟。
- I 盘基线文件已定位为 `mur-design-service-restart-20260728-235851\library.json`；首次 Python 结构化比对因中文路径编码失败，改用 PowerShell 解析。
