# Page Recognition Golden Evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a deterministic, fail-closed offline evaluator for manually saved page-classification gold samples without enabling or writing automatic classifications.

**Architecture:** Add a standalone standard-library Python module that accepts three JSON contracts: gold set, predictions, and an explicit policy. It validates and normalizes inputs, computes metrics, applies hard and policy gates, and emits a deterministic report with the complete policy and SHA-256. Tests and sanitized fixtures are isolated from `server.py` and `workspace_data`.

**Tech Stack:** Python 3.12 standard library (`argparse`, `copy`, `hashlib`, `json`, `math`, `pathlib`, `unittest`).

---

### Task 1: Write Contract And Metric Tests First

**Files:**
- Create: `test_page_recognition_evaluation.py`
- Create: `test_fixtures/page_recognition_evaluation/golden-set.json`
- Create: `test_fixtures/page_recognition_evaluation/predictions.json`
- Create: `test_fixtures/page_recognition_evaluation/test-policy.json`

- [x] **Step 1: Create sanitized fixtures**

Use four manually saved gold samples covering a normal XXX-YYY page and a fixed-name page. Every gold sample includes trusted `target_state.manual_classification`; predictions do not submit that state. Mark the policy with `policy_scope=test`, `reviewed_by=test-fixture`, four minimum gold samples, two minimum auto-save samples, 1.0 component/name precision thresholds, and 0.0 maximum error rate. Predictions contain two correct auto-save simulations and two explicit pending decisions.

- [x] **Step 2: Write failing tests for the wished-for API**

Import and call:

```python
from page_recognition_evaluation import (
    evaluate_page_recognition,
    evaluate_page_recognition_files,
    policy_sha256,
)
```

The test class must assert:

```python
report = evaluate_page_recognition(gold_set, predictions, policy)
self.assertTrue(report["gate_passed"])
self.assertFalse(report["automatic_saving_enabled"])
self.assertEqual(report["metrics"]["sample_count"], 4)
self.assertEqual(report["metrics"]["auto_save_count"], 2)
self.assertEqual(report["metrics"]["xxx_precision"], 1.0)
self.assertEqual(report["metrics"]["yyy_precision"], 1.0)
self.assertEqual(report["metrics"]["full_name_precision"], 1.0)
self.assertEqual(report["metrics"]["auto_save_coverage"], 0.5)
self.assertEqual(report["metrics"]["error_auto_save_rate"], 0.0)
self.assertEqual(report["metrics"]["pending_rate"], 0.5)
self.assertEqual(report["metrics"]["manual_classification_override_risk"], 0.0)
```

Add independent tests for rejected non-manual gold, missing/invalid/unknown policy, zero auto-save denominator, insufficient samples, wrong XXX/YYY/full name, unknown XXX, incomplete/unstructured output, manual override attempts, deterministic policy hashes, file loading, and CLI exit codes.

- [x] **Step 3: Run RED and verify the expected failure**

Run:

```powershell
& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py
```

Expected: import failure because `page_recognition_evaluation` does not exist. This is the required TDD RED evidence.

### Task 2: Implement Policy And Gold Contract Validation

**Files:**
- Create: `page_recognition_evaluation.py`
- Test: `test_page_recognition_evaluation.py`

- [x] **Step 1: Define only contract constants and deterministic serialization**

```python
SUPPORTED_POLICY_VERSION = "page-recognition-policy/v1"
GOLD_SCHEMA_VERSION = "page-recognition-golden-set/v1"
PREDICTIONS_SCHEMA_VERSION = "page-recognition-predictions/v1"
REPORT_SCHEMA_VERSION = "page-recognition-evaluation-report/v1"

def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

def policy_sha256(policy: object) -> str | None:
    if not isinstance(policy, dict):
        return None
    return hashlib.sha256(canonical_json(policy).encode("utf-8")).hexdigest()
```

- [x] **Step 2: Validate policy without threshold defaults**

Implement `_validate_policy(policy)` so every required field is read from the object. Enforce known version, scope/reviewer pairing, positive integer counts, and finite 0..1 rates. Return stable error codes rather than raising for contract failures.

- [x] **Step 3: Validate prefixes and manual-only gold samples**

Implement `_validate_gold_set(gold_set)` to return valid samples, a prefix registry, dataset ID, and stable errors. Require `manual_classification is True`, `source == "manual"`, no candidate, trusted target state, registered XXX using the formal empty/reserved/hyphen rules, complete non-reserved YYY for ordinary prefixes, exact composed label, and unique IDs.

- [x] **Step 4: Run targeted tests**

```powershell
& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py
```

Expected: policy/gold tests progress to GREEN; metric tests may remain failing until Task 3.

### Task 3: Normalize Predictions, Compute Metrics, And Apply Gates

**Files:**
- Modify: `page_recognition_evaluation.py`
- Test: `test_page_recognition_evaluation.py`

- [x] **Step 1: Normalize predictions fail-closed**

Implement `_normalize_predictions(predictions, samples, prefixes)` so explicit pending is valid, while unknown/incomplete/unstructured auto-save, reserved YYY, missing/duplicate/extra predictions, and manual override attempts produce hard-failure codes. Manual protection comes only from gold `target_state`; invalid auto-save attempts become effective pending decisions.

- [x] **Step 2: Compute all metrics with explicit denominators**

Implement `_compute_metrics(samples, normalized_predictions, override_attempt_count, rejected_gold_count)` with `None` for any zero-denominator rate. Count fixed-name empty YYY as a normal YYY comparison. Display ratios may be rounded, but `_apply_metric_gates` must compare raw counts and denominators with `Fraction`.

- [x] **Step 3: Build the deterministic report and gate**

```python
def evaluate_page_recognition(gold_set: object, predictions: object, policy: object) -> dict:
    ...
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "gate_passed": not hard_failures and not gate_failures,
        "automatic_saving_enabled": False,
        "policy": copy.deepcopy(policy) if isinstance(policy, dict) else policy,
        "policy_version": policy.get("policy_version") if isinstance(policy, dict) else None,
        "policy_sha256": policy_sha256(policy),
        "gold_dataset_id": dataset_id,
        "gold_sha256": canonical_sha256(gold_set),
        "predictions_sha256": canonical_sha256(predictions),
        "metrics": metrics,
        "hard_failures": sorted(set(hard_failures)),
        "gate_failures": sorted(set(gate_failures)),
    }
```

Gate failures must include invalid contracts, minimum sample failures, zero denominators, metric threshold failures, and any nonzero manual override attempts. No path may read a missing threshold from a constant.

- [x] **Step 4: Run GREEN**

```powershell
& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py
```

Expected: all evaluator tests pass with no warnings.

### Task 4: Add File Runner And JSON CLI

**Files:**
- Modify: `page_recognition_evaluation.py`
- Test: `test_page_recognition_evaluation.py`

- [x] **Step 1: Add file evaluation**

Implement `evaluate_page_recognition_files(gold_path, predictions_path, policy_path)` using UTF-8 `json.load`. File/JSON failures must return the same report schema with `gate_passed=false`, `automatic_saving_enabled=false`, and stable input error codes.

- [x] **Step 2: Add CLI**

Implement `main(argv=None)` with required `--gold`, `--predictions`, and `--policy`. Print deterministic UTF-8 JSON; return 0 only when the gate passes, otherwise 1.

- [x] **Step 3: Verify the fixture command**

```powershell
& $env:PYTHON_BIN page_recognition_evaluation.py --gold test_fixtures/page_recognition_evaluation/golden-set.json --predictions test_fixtures/page_recognition_evaluation/predictions.json --policy test_fixtures/page_recognition_evaluation/test-policy.json
```

Expected: complete JSON report, `gate_passed=true`, `automatic_saving_enabled=false`, and process exit 0.

### Task 5: Documentation, Planning, And Full Verification

**Files:**
- Modify: `.planning/20-page-recognition/task_plan.md`
- Modify: `.planning/20-page-recognition/findings.md`
- Modify: `.planning/20-page-recognition/progress.md`

- [x] **Step 1: Record metric definitions and run commands**

Update scoped planning with the exact files, TDD RED/GREEN evidence, metric formulas, policy hash behavior, test policy warning, and confirmation that no formal data or production policy exists.

- [x] **Step 2: Run fresh targeted and full Python verification**

```powershell
& $env:PYTHON_BIN -m unittest test_page_recognition_evaluation.py
& $env:PYTHON_BIN -m unittest
& $env:PYTHON_BIN -m py_compile server.py page_recognition_evaluation.py
```

Expected: evaluator tests pass; full suite includes the original 58 tests plus the new evaluator tests; compilation exits 0.

- [x] **Step 3: Run necessary Node regressions**

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_page_naming_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_composition_export_ui.js
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' test_taxonomy_drag.js
```

Expected: all three helper suites pass. No browser run is required because no UI code changes.

- [x] **Step 4: Inspect branch scope**

```powershell
git status --short
git diff --check
git diff --stat
```

Expected: only the evaluator, sanitized fixtures, scoped planning, design, plan, and tests changed; no `workspace_data`, webpage, dependency, generated, infra, deploy, or secret paths.

- [x] **Step 5: Stop for 00 review**

Do not merge to `main`, create a production policy, enable auto-save, or write `system-auto`. Report files, verification evidence, remaining risks, and the recommended next stage.

### 00 First Review Rework

**Files:**
- Modify: `page_recognition_evaluation.py`
- Modify: `test_page_recognition_evaluation.py`
- Modify: `test_fixtures/page_recognition_evaluation/golden-set.json`
- Modify: `test_fixtures/page_recognition_evaluation/predictions.json`
- Modify: scoped planning and this design/plan pair

- [x] Trusted manual target state received an independent RED and GREEN.
- [x] Complete gold/predictions canonical hashes received an independent RED and GREEN.
- [x] Raw Fraction policy comparison received an independent RED and GREEN.
- [x] Formal XXX registry validation received an independent RED and GREEN.
- [x] Reserved gold/prediction YYY validation received an independent RED and GREEN.
- [x] Run fresh full verification, stage all ten delivery files, and audit the cached diff without committing.

### 00 Second Review Rework

**Files:**
- Modify: `page_recognition_evaluation.py`
- Modify: `test_page_recognition_evaluation.py`
- Modify: scoped planning and this design/plan pair

- [x] Add an independent memory-API RED covering gold/predictions with NaN, Infinity, and -Infinity.
- [x] Add an independent file/CLI RED covering the same six non-canonical input combinations.
- [x] Treat null gold/predictions canonical hashes as stable hard failures and force `gate_passed=false`.
- [x] Parse JSON files with non-standard constants rejected as `invalid_json`.
- [x] Run fresh full verification, re-stage the original ten delivery files, and repeat cached safety gates without committing.
