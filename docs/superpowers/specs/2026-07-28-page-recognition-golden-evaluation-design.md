# 页面识别黄金评测集契约与精度门禁设计

## 目标

建立一个与正式资料库隔离、可复现、默认关闭自动保存的离线评测工具。工具只评估“如果未来启用自动保存，会发生什么”，不调用现有页面保存 API，不写入 `workspace_data`，也不改变网页行为。

## 范围

本阶段包含：

- 人工黄金标准契约。
- 显式 policy 契约与确定性哈希。
- 页面类型（XXX）、细节类型（YYY）和完整名称的独立指标。
- 自动保存覆盖率、错误自动保存率、待确认率和人工分类覆盖风险。
- fail-closed 预测规范化和精度门禁。
- 脱敏测试夹具、标准库 Python 模块和命令行运行方式。

本阶段不包含：

- `system-auto` 正式写入。
- 自动保存开关或生产 policy。
- 正式黄金集生成、读取或复制。
- 网页、现有 API、图片素材分类和 PPT 导出修改。
- 第三方依赖。

## 文件边界

- `page_recognition_evaluation.py`：独立纯评测模块和 JSON CLI。
- `test_page_recognition_evaluation.py`：契约、指标、硬门禁、哈希和 CLI 单元测试。
- `test_fixtures/page_recognition_evaluation/golden-set.json`：脱敏人工黄金标准。
- `test_fixtures/page_recognition_evaluation/predictions.json`：脱敏模拟预测。
- `test_fixtures/page_recognition_evaluation/test-policy.json`：仅用于测试的小型显式策略。

模块不导入 `server.py`，避免触发资料目录初始化或把评测契约耦合到运行中服务。

## Policy 契约

policy 必须是 JSON 对象，并完整包含：

```json
{
  "policy_version": "page-recognition-policy/v1",
  "policy_id": "unit-test-only",
  "policy_scope": "test",
  "reviewed_by": "test-fixture",
  "minimum_gold_sample_count": 4,
  "minimum_auto_save_sample_count": 2,
  "minimum_xxx_precision": 1.0,
  "minimum_yyy_precision": 1.0,
  "minimum_full_name_precision": 1.0,
  "maximum_error_auto_save_rate": 0.0
}
```

规则：

- 当前只支持 `page-recognition-policy/v1`；未知版本直接失败。
- 两个最小样本数字段必须是大于 0 的整数，布尔值不视为整数。
- 四个比率字段必须是 0 到 1 的有限数字，布尔值不视为数字。
- `policy_scope` 只能为 `test` 或 `production`。
- 测试策略必须使用 `policy_scope=test` 且 `reviewed_by=test-fixture`。
- 生产策略必须使用 `policy_scope=production` 且 `reviewed_by=00`。本阶段不提供生产策略文件。
- 评测函数没有任何业务阈值默认值。缺字段或非法字段只生成失败报告，不猜测值。
- policy 必须能编码为严格 JSON；NaN、Infinity 或其他非规范 JSON 值产生 `policy:not_canonical_json`，哈希为 `null`，失败报告以明确字符串标记保留非法值并保持可序列化。
- 人工覆盖风险和结构完整性是硬门禁，不进入 policy，因此不可放宽。

policy 哈希为完整 policy 对象经 UTF-8、键排序、紧凑 JSON 编码后的 SHA-256 小写十六进制值。报告同时内嵌原始 policy 对象、`policy_version` 和哈希。

## 黄金集契约

黄金集使用 `page-recognition-golden-set/v1`：

```json
{
  "schema_version": "page-recognition-golden-set/v1",
  "dataset_id": "sanitized-unit-fixture",
  "page_name_prefixes": [
    {"id": "story", "name": "故事线", "allow_without_suffix": false}
  ],
  "samples": [
    {
      "sample_id": "gold-001",
      "manual_classification": true,
      "target_state": {"manual_classification": false},
      "classification": {
        "source": "manual",
        "prefix_id": "story",
        "prefix": "故事线",
        "suffix": "空间定位",
        "label": "故事线-空间定位"
      }
    }
  ]
}
```

只有同时满足以下条件的样本才是有效标准答案：

- `manual_classification` 严格为 `true`。
- `classification.source` 严格为 `manual`。
- 不含 `classification_candidate`。
- `target_state.manual_classification` 必须是显式布尔值，并作为评测器判断人工覆盖风险的唯一可信来源。
- `prefix_id` 指向黄金集内已登记 XXX，且 `prefix` 与登记名称一致。
- XXX 名称去除首尾空白后不得为空、不得使用待确认/其他/未知类保留名称、不得包含连字符。
- 固定名称 XXX 的 YYY 必须为空，label 必须等于 XXX。
- 普通 XXX 的 YYY 必须非空且不得使用待确认/其他/未知类保留值，label 必须精确等于 `XXX-YYY`。
- `sample_id` 非空且唯一。

任何 `system-candidate`、`controlled`、`memory`、`memory-label`、`system-auto`、待确认或结构不完整记录都会被拒绝，整次门禁失败。无效样本不会进入有效样本分母，同时报告拒绝原因和数量。

## 预测契约

预测使用 `page-recognition-predictions/v1`，通过 `sample_id` 与黄金集对齐。每条预测必须包含：

- `decision`：只能是 `auto-save` 或 `pending`。
- 当 `decision=auto-save` 时，`classification` 必须是包含 `prefix_id`、`suffix` 和 `label` 的对象。

prediction 不提交、也不能决定目标的人工保护状态。人工保护状态只从对应 gold sample 的 `target_state.manual_classification` 读取；prediction 中即使出现旧的同名字段，也不参与判断。

显式 `pending` 是合法弃权，不要求分类结构。以下情况会被规范化为有效决策 `pending`，同时记录不可配置硬失败：

- 缺少预测或预测无法结构化。
- decision 非法。
- auto-save 分类不是对象、字段缺失或名称组合不一致。
- `prefix_id` 未在黄金集 XXX 注册表中。
- 普通 XXX 缺少 YYY、使用保留 YYY，或固定名称带有 YYY。
- auto-save 企图命中 gold `target_state` 标记的人工分类目标。

额外预测、重复预测 ID 和重复黄金样本 ID同样使门禁失败。

## 指标定义

所有指标均使用规范化后的有效决策：

| 指标 | 定义 |
| --- | --- |
| `sample_count` | 有效人工黄金样本数 |
| `auto_save_count` | 规范化后仍为 auto-save 的样本数 |
| `pending_count` | 规范化后为 pending 的样本数 |
| `xxx_precision` | auto-save 中 `prefix_id` 与 gold 相同的数量 / auto-save 数 |
| `yyy_precision` | auto-save 中 `suffix` 与 gold 相同的数量 / auto-save 数；固定名称的空 YYY 正常参与比较 |
| `full_name_precision` | auto-save 中完整 label 与 gold 相同的数量 / auto-save 数 |
| `auto_save_coverage` | auto-save 数 / 有效黄金样本数 |
| `error_auto_save_rate` | auto-save 中完整 label 错误的数量 / auto-save 数 |
| `pending_rate` | pending 数 / 有效黄金样本数 |
| `manual_classification_override_risk` | 人工覆盖企图数 / 有效黄金样本数 |

报告同时输出三个计数：`incorrect_auto_save_count`、`manual_classification_override_attempt_count` 和 `rejected_gold_sample_count`。

若有效黄金样本分母或 auto-save 分母为 0，相应比率为 JSON `null`，门禁直接失败，不使用 0 或 1 代替。

报告中的比率可舍入到 12 位用于展示，但门禁不读取展示比率。门禁使用标准库 `Fraction(原始正确数, 原始分母)` 与显式 policy 十进制值精确比较，避免边界值因四舍五入被错误放行。

## 门禁判定

只有同时满足以下条件时 `gate_passed=true`：

1. policy 完整、合法且版本已知。
2. 黄金集和预测顶层契约合法。
3. 没有被拒绝的黄金样本、重复/额外/缺失预测或预测硬失败。
4. 有效黄金样本数达到 `minimum_gold_sample_count`。
5. auto-save 数达到 `minimum_auto_save_sample_count`，且所有指标分母非 0。
6. XXX、YYY、完整名称精确率分别达到 policy 下限。
7. 错误自动保存率不超过 policy 上限。
8. 人工分类覆盖企图数严格等于 0。

`automatic_saving_enabled` 在本阶段的所有报告中固定为 `false`。该字段表达产品状态，不是 policy 阈值，也不能被输入覆盖。

## 报告契约

报告使用 `page-recognition-evaluation-report/v1`，至少包含：

- `gate_passed` 和 `automatic_saving_enabled=false`。
- 完整 `policy`、`policy_version` 和 `policy_sha256`。
- `gold_dataset_id`、完整 gold 的 `gold_sha256` 和完整 predictions 的 `predictions_sha256`。
- 完整 metrics 对象和计数。
- 稳定排序的 `hard_failures` 与 `gate_failures`。

报告不包含时间戳，保证同样输入产生字节级稳定的 JSON 内容。

gold 和 predictions 必须都是 canonical JSON。内存 API 中任一对象含 NaN、Infinity、-Infinity 或其他无法严格编码的值时，对应哈希为 `null`，并产生稳定的 `gold:not_canonical_json` 或 `predictions:not_canonical_json` hard failure，门禁不得通过。文件入口使用严格 JSON parser；上述非标准常量直接返回 `input:gold:invalid_json` 或 `input:predictions:invalid_json`，CLI 退出码为 1。

## 运行方式

测试夹具评测：

```powershell
& $env:PYTHON_BIN page_recognition_evaluation.py `
  --gold test_fixtures/page_recognition_evaluation/golden-set.json `
  --predictions test_fixtures/page_recognition_evaluation/predictions.json `
  --policy test_fixtures/page_recognition_evaluation/test-policy.json
```

门禁通过时进程退出码为 0，失败时为 1；两种情况都向标准输出写完整 JSON 报告。输入文件无法读取、JSON 无效或含 NaN/Infinity/-Infinity 等非标准常量时同样输出失败报告。

## 测试矩阵

- 合法脱敏夹具生成所有要求指标、完整 policy 和稳定哈希。
- 相同 dataset ID 下任一 gold/predictions 内容变化会改变对应哈希，单纯键顺序变化不会。
- 内存 API 对 gold/predictions 各自的 NaN、Infinity、-Infinity 产生稳定 hard failure，哈希为 null 且门禁失败。
- 文件和 CLI 对两类输入中的三种非标准常量均返回 `invalid_json`，CLI 退出码为 1。
- prediction 自报人工状态不能绕过 gold `target_state` 的人工保护。
- 非人工 gold 来源逐类拒绝。
- 缺字段、非法比率/计数、未知 policy 版本失败。
- 非有限 policy 数值生成严格 JSON 失败报告，不产生 policy 哈希。
- 样本不足、auto-save 分母为 0、精度不足和错误率超限失败。
- 门禁使用原始 Fraction；展示舍入值跨过阈值时仍按原始比例判定。
- XXX 注册表拒绝空白、保留名和连字符；gold/prediction 普通 YYY 拒绝正式保留值。
- 未知 XXX、缺 YYY、label 不一致和无法结构化结果被强制 pending，并作为硬失败。
- 人工分类覆盖企图被强制 pending，风险计数大于 0 且门禁失败。
- 相同 policy 不同键顺序产生相同哈希。
- CLI 对通过/失败分别返回 0/1，报告始终声明自动保存关闭。

## 数据安全与后续阶段

本阶段的所有样本名称和内容均为人工编写的脱敏测试值。正式黄金集以后由 00 从已验证备份中受控生成，经过脱敏后再交给评测流程。任务 20 不读取、链接、复制或迁移正式 `workspace_data`。

第一轮正式统计完成后，由 00 制定并审核生产 policy。系统不能根据测试夹具、启发式置信度或当前代码常量自行推导正式阈值。
