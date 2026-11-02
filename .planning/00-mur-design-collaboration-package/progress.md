# 工作记录

## 2026-11-03

- 已读取项目 `AGENTS.md`、`MEMORY.md`、`README.md`、`start.ps1`、`.gitignore` 与当前 Git 状态。
- 已确认当前任务只做可移植开发交付，不上传远程仓库、不复制正式数据。
- 系统 Python 的 planning catch-up 因解释器初始化错误失败，已记录并停止重复尝试。
- 已盘点 production/test imports：基础包包括 Pillow、python-pptx、pypdf，PDF 渲染使用可选 pypdfium2，测试使用 reportlab；本地模型依赖是另一套 CUDA/模型运行环境，不应塞入轻量依赖清单。
- `codex_app__load_workspace_dependencies` 的动态调用在本桌面执行环境不可用；一次包版本查询因字符串转义错误失败，当前没有改文件或安装依赖。
- 多步骤 UI 工作清单工具未暴露；已在 scoped `task_plan.md` 维护持久化勾选清单。
- `requirements.txt`、`requirements-dev.txt`、`.env.example`、`DEVELOPMENT.md` 和 `test_portable_development_package.py` 已新增；`start.ps1` 已移除 Codex 绝对 Python 路径并优先选择项目 `.venv`。
- TDD RED/GREEN 证据：目标契约测试先有 3 项预期失败，修改后 4/4 通过；`git diff --check` 通过。
- `.gitignore` 已忽略 `workspace_data/`、outputs、设计资料、日志、备份、临时文件、压缩包及 `.env`；受保护路径跟踪扫描为 0。
- 完整 Python 第一轮 171/171、Node 7/7、Python 编译、PowerShell 语法解析、`git diff --check` 均通过。
- 新增环境模板路径泄漏测试，RED 确认会拦住 K 盘机器专属路径；模板已改为空白变量。下一步做变更后最终复跑及正式数据目录元信息/忽略检查。
- 交付后最终验证：目标契约 5/5；完整 Python 172/172；Node 7/7；Python 编译、PowerShell 解析、`git diff --check` 均通过；受保护路径忽略检查通过且 Git 跟踪数为 0。
- README 已链接 `DEVELOPMENT.md`。当前未配置 Git remote；不会擅自创建远程仓库、上传或邀请朋友。
- 源代码快照方式待用户选择：远程私有 Git 仓库适合持续协作，I 盘 ZIP 只适合作为一次性传递；两者都排除正式资料。
- 已生成 I 盘源代码快照：`I:\Codex镜像\codex临时文件\mur-design-source-package-20261103-021111.zip`，40 个条目，246681 字节，SHA-256=`145D561AD50F859B93DCA43C3365A9D7086BF96970CAD19E23F61BA00E4AC138`。内容校验确认正式数据、导出、日志、备份、内部 planning 和真实 `.env` 均为 0。
- 压缩前的 I 盘展开目录因系统递归删除防护未清理，仍位于同一临时目录；不在项目工作区，也不含正式资料。
