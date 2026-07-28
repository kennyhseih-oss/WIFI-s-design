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

## 二次验收待核

- Task 20 汇报五项缺陷均已修复，目标测试从 13 项增至 18 项；当前仅视为待独立复核的交付声明。
- 10 个交付文件已暂存，未暂存和未跟踪文件均为 0；二次验收不代提交、不合并、不启用自动保存。
- 需额外确认非有限 JSON 数值导致 canonical 哈希为空时是否强制失败，以及旧 `target_manual_classification` 字段是否应被严格拒绝。
- 二次 staged 边界独立复核：10 个新增文件、1810 行，`git diff --cached --check` 通过，未见未暂存或未跟踪项。
- 返工代码静态入口已确认：gold `target_state.manual_classification`、canonical 输入哈希、原始计数 `Fraction` 门禁、XXX/YYY 保留值校验均存在；是否完整 fail-closed 仍以独立探针为准。
- 新增静态风险待探针：`canonical_sha256()` 对非有限 JSON 数值返回 `None`，而 gold/prediction 结构校验可能忽略携带该值的额外字段；必须确认不能出现输入指纹为空但 `gate_passed=true`。
- 旧 prediction 字段 `target_manual_classification` 当前未被读取；需对照设计中的严格输入契约判断“忽略”还是“拒绝”才是预期行为。
- 现有 18 项测试仅覆盖非有限 policy；`evaluate_page_recognition()` 未将空的 gold/predictions 哈希计入 hard failure，且 `_load_json()` 使用 Python 默认解析器会接受 `NaN`。该风险已形成可达静态路径，待内存与文件入口双探针确认。
- 五项返工对应测试均存在：权威 gold 人工状态、完整输入哈希、原始分数门禁、非法 XXX、保留 YYY。
- 设计明确 prediction 中旧人工状态字段即使出现也“不参与判断”；当前忽略行为符合契约，不列为缺陷。
- 设计要求文件/JSON 失败必须 fail-closed，报告还必须绑定完整 gold/predictions SHA-256；因此文件入口接受非标准 `NaN/Infinity` 并可能产生空输入指纹仍是有效待验风险。
- 独立探针已确认人工保护状态来自 gold，完整 gold/predictions 内容变化会改变各自 64 位哈希。
- **新增缺陷已实证**：在 gold 的额外字段或 prediction 的 pending reason 注入 `NaN` 后，报告对应 SHA-256 为 `null`，但 `gate_passed=true` 且无 hard failure；模拟文件入口也接受 `NaN`、不返回 `invalid_json`。这破坏完整输入指纹和 fail-closed 文件契约。
- 五项旧缺陷的独立探针现已全部通过：gold 权威人工状态阻断覆盖、gold/predictions 内容变更改变哈希、真实 2/3 低于阈值时失败、空白/保留/连字符 XXX 全部拒绝、gold/prediction 保留 YYY 全部拒绝。
- 舍入探针证据：`correct_xxx_count=2`、`auto_save_count=3`、展示值 `0.666666666667`，仅产生 `gate:xxx_precision`，无 hard failure，证明门禁已基于原始分数。
- 二次独立回归：目标测试 18/18、完整 Python 76/76、`server.py` 与评测模块编译通过，3 组 Node 回归全部通过。
- CLI 正常夹具：退出码 0、`gate_passed=true`、`automatic_saving_enabled=false`、hard/gate failure 均为 0；policy/gold/predictions SHA-256 分别为 `57eab999...445e`、`d1b7a3f2...1a78`、`4a4a5ed3...f35`。
- staged 最终门禁：10 个文件，缺失/额外/受保护/>1MB/二进制/链接/未暂存/未跟踪/worktree 数据文件均为 0，`git diff --cached --check` 退出 0。

## 二次验收结论

- 当前结论：**不通过，需再返工 1 项 P1 后三次验收**。五项原缺陷均已修复，自动化和交付边界均通过，但非 canonical gold/predictions 可在完整输入指纹为 `null` 时得到 `gate_passed=true`，核心审计门禁仍不可信。
- 最小返工：先增加内存 API 与文件/CLI 的 RED，覆盖 gold/predictions 中 `NaN`、`Infinity`、`-Infinity`；再让非 canonical gold/predictions 产生稳定 hard failure，让文件入口按 `invalid_json` fail-closed。自动保存继续固定关闭。
- 00 本轮不允许提交、不合并、不创建生产 policy、不接触正式数据。

## 三次验收待核

- Task 20 汇报已为 gold/predictions 的 `NaN`、`Infinity`、`-Infinity` 增加内存与文件/CLI 共 12 个 fail-closed 子场景；当前仅视为待独立复核声明。
- 交付仍为原 10 个 staged 文件，新增总量从二次验收的 1810 行变为 1935 行；未提交、未合并。
- main 当前仅有 00 的三份 scoped 验收记录未提交；本轮不代 Task 20 提交。
- 静态审查确认修复范围最小：内存入口在报告构造前计算 gold/predictions canonical 哈希，空哈希分别加入稳定 hard failure；文件入口通过 `parse_constant` 将非标准常量映射为 `input:<类型>:invalid_json`。
- 新增两项测试覆盖 gold/predictions × NaN/正 Infinity/负 Infinity：内存 6 个子场景与文件/CLI 6 个子场景，并检查自动保存关闭、空哈希或 invalid_json、CLI 退出码 1 和严格 JSON 报告。
- 三次验收独立探针 12/12 通过：内存 6/6 均为空对应哈希、稳定 `not_canonical_json`、严格 JSON 报告和门禁失败；真实临时文件/CLI 6/6 均为对应 `invalid_json`、退出码 1，自动保存始终关闭。
- 三次验收完整自动化：目标测试 20/20、完整 Python 78/78、`server.py` 与评测模块编译通过，3 组 Node 回归全部通过。
- 正常 CLI 复核：退出码 0、`gate_passed=true`、`automatic_saving_enabled=false`、hard/gate failure 均为 0；policy/gold/predictions SHA-256 分别保持 `57eab999...445e`、`d1b7a3f2...1a78`、`4a4a5ed3...f35`。
- 三次 staged 最终门禁：10 文件，缺失/额外/受保护/>1MB/二进制/链接/未暂存/未跟踪/worktree 数据文件均为 0，`git diff --cached --check` 退出 0。

## 三次验收结论

- **通过：允许 Task 20 自行提交。** 6 个内存非有限值场景和 6 个文件/CLI 场景均 fail-closed；五项先前缺陷继续通过；完整自动化、CLI 与交付边界均有独立证据。
- 提交前后约束不变：仅提交当前 10 个 staged 文件；不合并 main；不创建生产 policy；不启用自动保存；不触碰正式数据。
- Task 20 提交后必须返回提交哈希。00 将对该提交作最终范围审查，再决定是否合并 main。正式黄金集与生产 policy 仍未制定，属于后续阶段风险而非本提交阻塞项。

## 提交审查

- Task 20 提交 `a1a3aa4d8723c8fb6db391ad454b98cf6680a488`：父提交为验收基线 `079e6a63e8b33a0a77d1e426ba585539500f450e`，位于 `task/20-page-recognition`，主题为 `feat: add page recognition evaluation gate`。
- 提交差异恰为三次验收过的 10 个新增文件、1935 行；无额外路径。Task 20 worktree 已清洁，尚未合并。
- 提交对象新鲜验证：目标 Python 20/20、完整 Python 78/78、双文件编译、三组 Node 回归全部通过。
- 已从干净 main 受控合并 `task/20-page-recognition`，无冲突；合并结果新增仍为同一 10 个文件、1935 行。合并后回归待完成。
- 合并后 main 回归：目标 Python 20/20、完整 Python 78/78、双文件编译、三组 Node 回归全部通过。
- 合并结果 `86d273317cfa8d80e3a42992363bb9dbb0514aac`：父提交为 `3e63b6a` 与 Task 20 `a1a3aa4`；正常 CLI 退出码 0、门禁通过、自动保存关闭，三项 SHA-256 保持不变。
- 正式 `workspace_data` 现有 1143 个文件，但合并差异未包含该目录；受保护路径未被跟踪或修改。

## 集成交接结论

- Task 20 已完成三次验收、提交并合并 main，当前没有待修复的验收阻塞项。
- 正式黄金集、生产 policy 和自动保存仍未制定或启用；后续任务不得把测试 policy 当作生产策略。
- Task 20 分支与 worktree 暂保留，便于审计和回滚；未执行删除操作。
- Task 30 00 验收：识别归一化已拒绝跨类别具体类型，地毯别名归入饰品/地毯；人工已保存和 manual-draft 均受保护；不确定结果保留待确认/其他。独立目标测试 10/10，完整 Python 88/88，Node 三组均通过。
- Task 30 00 集成：提交 `e4ba9df` 仅包含 server.py、web/app.js、隔离测试和三份 planning 记录；合并 main 为 `a90b6ab`，正式 workspace_data、依赖清单和自动保存均未变更。
- Task 10 00 验收重点：导入严格入口只复用资料库已有完整“页面类型-细节类型”名称；未知 XXX 或未登记 YYY 统一待确认；上传超过 400MB fail-closed，导入异常只清理本次生成的原文件/资产/预览；成功路径不再调用宽松候选命名。
- Task 10 00 集成：提交 `05aa692` 及合并 `cbeebe3`；独立目标 36/36、完整 main 96/96、Node 三组均通过，未新增依赖或正式数据变更。
