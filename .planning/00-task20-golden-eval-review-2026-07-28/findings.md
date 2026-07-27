# Task 20 黄金评测第一阶段 00 验收发现

- Task 20 汇报的 worktree 为 `G:\软装设计软件\.worktrees\20-page-recognition`，分支为 `task/20-page-recognition`。
- 00 将以实际差异、代码语义和新鲜测试结果为准，不直接接受任务口头结论。
- 按项目多代理限制，本轮不派审查子代理，由 00 执行独立代码审查。
- 实际隔离检查：Task 20 与 main 均从 `079e6a63e8b33a0a77d1e426ba585539500f450e` 开始；分支正确，10 个未提交文件全部属于模块、测试、夹具、文档和 scoped planning，tracked diff 为 0。
- worktree 内 `workspace_data` 是普通空目录，0 文件、无链接目标，不指向主工作区正式数据。
- 初步待验证问题 A：`target_manual_classification` 来自 predictions 输入；如果它是被测系统自报，评测器无法独立识别“错误地把人工页面标为 false”的覆盖企图。
- 初步待验证问题 B：黄金集 `page_name_prefixes` 只校验非空/唯一/布尔值，未校验 XXX 禁止连字符与保留名称；需对照设计契约确认。
- 设计文档明确把 `target_manual_classification` 定义为与 detached gold 来源不同的目标状态，但仍把该字段放在 predictions 输入中；设计未定义它必须由 00/评测器注入而不是由被测识别器自报，因此问题 A 仍成立为信任边界缺口。
- 设计和实现均未约束 XXX 名称禁止连字符、保留“待确认/其他”等值，问题 B 已确认。
- 待验证问题 C：报告只包含调用方可自由填写的 `gold_dataset_id`，没有 canonical gold/predictions SHA-256；相同 dataset ID 内容改变时，报告无法证明评测输入版本，不满足完整的可复现审计。
- 其余已读契约与实现一致：显式 policy、无默认阈值、严格 JSON、独立 XXX/YYY/完整名指标、invalid auto-save 强制 pending、自动保存固定关闭。

## 已确认的审查问题

- **P1 人工保护状态信任边界错误**：`target_manual_classification` 只存在于 predictions 输入。最小探针中相同 gold 与分类结果，仅把该字段从 `false` 改为 `true`，门禁即从通过变为失败；评测器不能识别被测系统错误自报 `false` 的覆盖企图。目标人工状态必须来自 00/评测夹具的权威输入，不得由 prediction 自报。
- **P1 报告不能绑定实际评测输入**：报告缺少 canonical `gold_sha256` 与 `predictions_sha256`。最小探针把 gold 的 YYY 和对应 prediction 一起改成另一合法值，保留相同 dataset ID，最终报告与原报告字节完全相同。该报告无法审计或复现具体输入。
- **P2 XXX 注册表未执行产品格式规则**：`_validated_prefixes()` 接受名称含连字符或保留值的前缀。最小探针用 `bad-prefix` 替换故事线 XXX 后，`gate_passed=true` 且无 hard failure，违反“XXX 不能包含连字符/系统不得产生非法 XXX”的既有契约。
- **P2 YYY 未执行正式保留值规则**：正式 `server.py:validate_page_name()` 拒绝 YYY 为 `PAGE_NAME_RESERVED_VALUES`，评测器只检查完整 label 是否等于保留值。探针使用 `故事线-待确认` 时 `gate_passed=true`、hard failure 为空，离线门禁会认可正式保存接口拒绝的名称。
- 舍入门禁探针首次没有成功把第三条样本规范化为 auto-save，结果被其他硬失败/样本数门禁污染；该项尚无结论，需按 fixture 的具体 sample ID 重构。
- **P1 门禁使用舍入后的比率，可能错误放行**：有效探针得到 `correct_xxx=2/3`，真实值 `0.6666666666666666` 低于阈值 `0.6666666666668`；报告先舍入为 `0.666666666667`，`_apply_metric_gates()` 再读取该值，最终错误地 `gate_passed=true`。门禁必须基于整数计数与分母或未舍入值，只对展示值舍入。

## 独立验证

- 目标测试 13/13、完整 Python 71/71、`server.py` 与评测模块编译、3 组 Node 回归全部通过。
- CLI 脱敏夹具：`gate_passed=true`、`automatic_saving_enabled=false`、hard/gate failure 均为 0；policy SHA-256 与任务汇报的 `57eab999...445e` 一致。
- 范围检查：10 个文件、受保护路径 0、大于 10 MB 文件 0、Python 文件尾随空白 0、worktree 数据文件 0。
- 10 个交付文件全部未跟踪，tracked/cached diff 均为 0；因此任务记录中的普通 `git diff --check` 不能覆盖新增文件。返工完成后必须先暂存，再运行 `git diff --cached --check` 和 staged 路径门禁，才能提交。

## 验收结论

- 当前结论：**不通过，返工后重新验收**。基础实现和测试运行正常，但 3 项 P1、2 项 P2 会让精度、人工保护或审计门禁产生不可信结果。
- 00 不提交 Task 20 的未提交文件、不合并 main、不创建生产 policy、不启用自动保存。
- 返工必须先为五项问题补 RED 测试，再做最小修复，同步设计、计划和 scoped planning；完成后暂存全部交付，运行 cached diff 门禁和完整回归，再交 00。
