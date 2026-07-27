# Mur Design 多任务开发治理规则

## 1. 目的与适用范围

本规则适用于 `00` 至 `90` 的全部长期 Codex 任务。目标是让任务可以独立积累上下文和开发，同时保证代码、正式数据、用户人工分类和发布过程可审计、可回滚。

`00 总控、架构与集成` 是唯一的集成入口。其他任务拥有功能领域，不拥有 `main`、正式数据或发布权限。

## 1.1 用户可见任务名称

所有长期任务的用户可见名称统一使用：

`Mur Design｜编号 功能名称`

功能名称必须使用用户能直接理解的中文，不显示 Git 分支、worktree、评测、policy 等内部术语。Git 分支和独立工作区仍使用下方表格中的内部名称，两者分开管理。

示例：

- `Mur Design｜00 总控、架构与集成`
- `Mur Design｜20 页面识别与分类记忆`
- `Mur Design｜30 图片资料库与素材识别`

## 2. 固定分支与独立工作区

| 任务 | Git 分支 | 独立工作区 |
| --- | --- | --- |
| 10 PPT/PDF 导入与项目数据 | `task/10-import-data` | `.worktrees/10-import-data` |
| 20 页面识别与分类记忆 | `task/20-page-recognition` | `.worktrees/20-page-recognition` |
| 30 图片资料库与素材识别 | `task/30-image-library-material-recognition` | `.worktrees/30-image-library-material-recognition` |
| 40 模板学习与版式结构 | `task/40-template-layout` | `.worktrees/40-template-layout` |
| 50 方案制作与智能搭配 | `task/50-composition` | `.worktrees/50-composition` |
| 60 预览、导出与 PPT 交付 | `task/60-export-delivery` | `.worktrees/60-export-delivery` |
| 70 大语言模型操作与长期记忆 | `task/70-llm-memory` | `.worktrees/70-llm-memory` |
| 80 UI/UX 与设计系统 | `task/80-ui-ux` | `.worktrees/80-ui-ux` |
| 90 性能与后台优化 | `task/90-performance` | `.worktrees/90-performance` |

工作区只能从已验证且干净的 `main` 创建。创建前必须满足：

- `git status --short` 没有输出。
- `.worktrees/` 已通过 `git check-ignore` 验证。
- 当前 `main` 有可识别的基线或发布标签。
- 00 已明确该任务可以开始修改代码。

创建命令由 00 执行，格式如下：

```powershell
git worktree add ".worktrees/20-page-recognition" -b "task/20-page-recognition" main
```

每个任务第一次创建时替换为表格中的目录和分支。不得在同一目录开启多个任务，也不得把 worktree 建在 `workspace_data`、I 盘备份目录或其他任务目录中。

## 3. 任务计划与上下文隔离

每个任务在自己的 worktree 中建立 `.planning/<task-id>/task_plan.md`、`findings.md` 和 `progress.md`。本地 `.planning/.active_plan` 只写当前任务 ID，并保持 Git 忽略。

任务只能更新自己的 scoped planning 目录。根目录 `task_plan.md`、`findings.md`、`progress.md` 是 00 的全局记录，功能任务不得直接覆盖。

每次开始开发前先读取 `AGENTS.md`、全局交接、自己的 scoped planning 文件和相关代码。禁止仅根据聊天记忆修改业务逻辑。

## 4. 代码与数据边界

Git 跟踪代码、测试、网页资源、设计/实施文档和长期规划记录。以下内容永不进入 Git：

- 正式 `workspace_data` 及其中的 `library.json`、原始 PPT、素材、预览、导出和日志。
- `outputs`、`设计方案资料`、本机备份、临时文件、缓存、依赖目录和编辑器状态。
- `.worktrees` 本身和 `.planning/.active_plan`。
- 环境变量文件、私钥、证书和凭据文件。

功能 worktree 不得链接、挂载或直接访问主工作区的正式 `workspace_data`。测试优先使用内存副本；确需浏览器验收时，只能在本任务未跟踪的 `workspace_data` 中放置最小测试副本。

正式数据的备份、迁移、恢复、清理和最终写入只能由 00 执行。人工保存分类具有最高优先级，任何识别或迁移不得覆盖。

## 5. 开发并发与文件冲突

同时活跃的任务最多 3 至 4 个。由于核心逻辑集中在 `server.py`、`web/app.js` 和 `web/app.css`，同一时间只能有一个任务主改同一个核心文件。

跨领域需求必须指定一个主任务。其他任务只提供评审、设计规则、性能证据或接口建议，不顺手扩大实现范围。

任务分支不得自行合并到 `main`，不得重写共享分支历史，不得强制推送。任务需要同步最新 `main` 时，先由 00 确认，再在任务分支合并 `main`；不对已共享分支执行 rebase。

## 6. 任务提交与交接

每个提交只包含一个可验证目的，提交信息使用以下前缀：

- `feat:` 新功能
- `fix:` 缺陷修复
- `perf:` 性能改进
- `refactor:` 不改变行为的结构调整
- `test:` 测试
- `docs:` 文档
- `chore:` 工程与基线维护

交给 00 前，功能任务必须提供：

- 分支与 worktree 名称。
- 修改目的、文件清单和公共接口影响。
- 正常、边界、异常测试的最新结果。
- UI 任务的桌面/移动截图；性能任务的修改前后测量。
- 是否触碰本地测试数据、是否存在正式数据风险。
- 已知限制和非破坏性回滚方法。
- 更新后的本任务 planning 记录。

## 7. 00 合并门禁

00 按以下顺序集成：

1. 检查任务交接记录和分支差异。
2. 确认没有正式数据、日志、缓存、凭据或大文件进入 Git。
3. 在任务分支运行相关测试。
4. 检查公共接口和其他调用方是否保持兼容。
5. 将任务分支以 `--no-ff` 合并到 `main`，保留任务边界。
6. 在 `main` 运行完整 Python、Node、编译、浏览器或交付验证。
7. 更新 00 全局记录并创建发布前恢复点。

存在未解释的测试失败、数据差异、浏览器错误、性能退化或冲突时，不得合并。

## 8. 正式数据发布规则

发布涉及正式数据时，必须由 00 顺序执行：

1. 确认 `main` 干净且完整回归通过。
2. 在 I 盘创建带时间戳的代码与正式数据备份。
3. 记录源文件数量、总字节和 SHA-256 清单。
4. 先在数据副本上执行迁移或识别并检查差异。
5. 明确用户人工分类、项目页数、素材数和记忆数不会丢失或被覆盖。
6. 必要时短暂停止服务，原子写入正式数据，然后恢复服务。
7. 验证健康接口、错误日志、正式数据计数和关键用户流程。
8. 创建 `mur-design-YYYYMMDD-HHMM` 发布标签并记录回滚点。

模型、识别任务和功能分支不得直接写正式数据库或 `workspace_data`。

## 9. 回滚规则

代码回滚优先使用 `git revert` 生成可审计的反向提交。需要检查旧版本时，从基线或发布标签建立只读恢复分支/worktree；禁止在未获用户明确授权时执行 `git reset --hard`。

正式数据回滚只能由 00 在服务停止且当前数据已另行备份后执行。恢复时使用 I 盘中哈希已验证的快照，先恢复到临时路径并校验，再以原子替换方式落盘；不得用旧备份覆盖用户后来新增的分类或项目。

## 10. 任务启用条件

10 至 90 可以开始接收上下文的条件：首次 Git 基线提交和 `baseline-2026-07-28` 标签存在、主分支干净、忽略规则验证通过、I 盘备份清单一致、完整回归通过。

10 至 90 可以开始修改代码的条件：对应独立 worktree/分支已创建、任务 planning 已隔离、00 已指定本轮主任务，且没有其他任务同时主改同一核心文件。
