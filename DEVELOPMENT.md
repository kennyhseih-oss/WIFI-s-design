# Mur Design 共同开发说明

这份说明给共同开发者使用。代码和正式设计资料必须分开管理：Git 仓库只保存代码、测试和文档；每个人的 `workspace_data` 都是本机私有资料。

## 第一次安装

需要 Windows、Python 3.11 或 3.12，以及 Git。Node.js 不是运行 Mur Design 的必需项，现有 Node 检查脚本只使用内置模块。

```powershell
git clone <私有仓库地址>
cd 软装设计软件
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

需要 PDF 原始页面渲染时，再额外运行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-pdf-rendering.txt
```

如果电脑没有 `py`，可以使用已安装的 `python` 命令创建虚拟环境。随后双击 `start.ps1`，或在 PowerShell 中运行它，浏览器会打开 `http://127.0.0.1:8765/`。

启动脚本优先使用项目内的 `.venv`，其次使用本机 `py`/`python`，不依赖任何开发者电脑的绝对路径。第一次启动会在本机创建被 Git 忽略的 `workspace_data` 和日志文件。

## 开发流程

1. 从最新 `main` 创建自己的分支，例如 `feature/描述`。
2. 只修改自己负责的功能和测试；不要把别人的 `workspace_data` 复制进仓库。
3. 提交前运行：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s . -p "test_*.py"
& .\.venv\Scripts\python.exe -m py_compile server.py page_structure_recognition.py page_recognition_evaluation.py
```

4. 推送分支并通过 Pull Request 合并。`main` 保持可运行，冲突、正式数据发布和跨任务改动交给 00 总控处理。

## 哪些资料不能提交或分享

以下内容属于本机正式资料或敏感信息，不要上传到 Git，也不要放进普通压缩包：

- `workspace_data/`：方案、原始 PPT/PDF、素材、预览、分类记忆和识别结果。
- `outputs/`、`设计方案资料/`、备份、临时文件和运行日志。
- `.env`、API Key、证书、私钥和本地模型目录。

`.gitignore` 已覆盖这些路径，但提交前仍要检查 `git status` 和 `git diff --stat`。如果朋友只需要体验功能，请另做脱敏、最小化的 `demo-data`，不要复制正式库。

## 可选能力

基础导入、页面识别和资料库运行依赖 `requirements.txt`。PDF 原始页面渲染是可选能力，单独安装 `requirements-pdf-rendering.txt`；缺少它时仍可读取 PDF 页面文字并使用近似预览。本地 Qwen 视觉模型还需要 NVIDIA/CUDA、额外的 PyTorch/Transformers 运行环境和模型文件；这些文件很大且不能随代码仓库分享。没有本地模型时，可以使用项目支持的云端识别接口，但 API Key 只能在本机临时配置，不能写进代码、日志或资料库。

## 真实资料共同使用

如果你们需要共同查看同一套真实方案，应单独制定加密备份、权限、同步和回滚方案。不要把正式 `workspace_data` 直接放进公开仓库、网盘共享链接或普通 ZIP。共同开发代码和共享真实资料是两个独立步骤。
