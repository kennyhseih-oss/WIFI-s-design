# 共同开发交付包调查

## 当前事实

- 项目入口为 `start.ps1` 和 `server.py`，默认地址为 `http://127.0.0.1:8765`。
- 当前 `start.ps1` 仍把 Codex 缓存中的 Python 绝对路径作为首选；脚本虽有 `py`/`python` 回退，但没有项目虚拟环境优先级。
- 根目录没有 `requirements.txt`、`pyproject.toml` 或 Docker 配置。
- `.gitignore` 已忽略 `workspace_data`、`outputs`、设计资料、日志、备份、临时文件、压缩包和本地密钥。
- `MEMORY.md` 规定正式数据、API Key、日志和备份不能进入共享包；正式数据迁移和发布由 00 控制。
- 当前主工作区有一个与本任务无关的未跟踪目录 `.planning/00-codex-history-dispatch-diagnosis/`，必须保留。

## 安全决策

- 交付包分为：代码仓库、脱敏示例数据、真实资料（仅在单独加密传输时提供）。
- 真实 `workspace_data` 不进入 Git，也不作为本轮构建输入。
- 不添加无法从现有代码确认的第三方依赖；依赖清单只记录实际 import/运行需要的包。

## 依赖初步盘点

- `server.py` 使用 Pillow、python-pptx、pypdf；PDF 页面渲染路径可选导入 pypdfium2。依赖因此分为基础 `requirements.txt` 与可选 `requirements-pdf-rendering.txt`。
- `vision_worker.py` 的本地视觉模型另依赖 torch、transformers、CUDA/NVIDIA 和模型文件；当前模型路径指向本机 K 盘，不能作为普通朋友安装的基础依赖。应在文档中列为可选的本机模型环境，并把云端/基础运行与本地模型能力区分开。
- `test_template_composition.py` 额外使用 reportlab 生成测试 PDF，属于开发/测试依赖，不是常规运行依赖。
- 源码搜索命令的 PowerShell 通配参数 `test_*.py` 曾触发 Windows 路径语法错误；前一段搜索仍返回了所需 imports，后续改用 `rg --glob`。
- bundled runtime 的动态查询工具在当前桌面会话不可用；一次包版本查询因 PowerShell 转义语法失败，尚未读取版本号。后续用更简单的命令查询，或采用宽松版本下限并说明需验证。
- 项目随附 Python 3.12.14 查询到已安装版本：Pillow 12.3.0、python-pptx 1.0.2、pypdf 6.10.0、pypdfium2 5.14.0、reportlab 4.4.9。未执行 pip 安装或升级。
- `git ls-files` 对 workspace_data、outputs、设计方案资料、导出、日志、备份和密钥模式的审计未发现受保护路径已被跟踪。
- `docs/multi-task-development-governance.md` 确认 00 负责正式数据、冲突和阶段集成；本轮保持一个实现者，不创建额外任务。

## 已实现

- 新增 `requirements.txt` 和 `requirements-dev.txt`，把运行依赖与测试用 reportlab 分开。
- `start.ps1` 去掉当前电脑 Codex Python 绝对路径，优先使用 `.venv`，再回退 `py`/`python`，并先创建本机忽略数据目录以承接日志。
- 新增无密钥 `.env.example`、`DEVELOPMENT.md` 和 `test_portable_development_package.py`。
- TDD RED：四项契约中 3 项按预期失败（依赖清单/开发说明/可移植启动）。GREEN 后 4/4 通过。
- 安全复核新增一项机器路径/密钥模板测试：先因 `.env.example` 含 K 盘个人路径而按预期失败；已将路径示例改为空变量，未写入任何密钥。
- 完整验证第一轮 Python 171/171、Node 7/7、编译、PowerShell 解析和 `git diff --check` 均通过；安全模板变更后需复跑最终验证。
