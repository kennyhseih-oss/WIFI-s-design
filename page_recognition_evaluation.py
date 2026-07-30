"""Deterministic offline evaluation for controlled page recognition."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Iterable


SUPPORTED_POLICY_VERSION = "page-recognition-policy/v1"
GOLD_SCHEMA_VERSION = "page-recognition-golden-set/v1"
PREDICTIONS_SCHEMA_VERSION = "page-recognition-predictions/v1"
REPORT_SCHEMA_VERSION = "page-recognition-evaluation-report/v1"

POLICY_FIELDS = (
    "policy_version",
    "policy_id",
    "policy_scope",
    "reviewed_by",
    "minimum_gold_sample_count",
    "minimum_auto_save_sample_count",
    "minimum_xxx_precision",
    "minimum_yyy_precision",
    "minimum_full_name_precision",
    "maximum_error_auto_save_rate",
)
POLICY_COUNT_FIELDS = (
    "minimum_gold_sample_count",
    "minimum_auto_save_sample_count",
)
POLICY_RATE_FIELDS = (
    "minimum_xxx_precision",
    "minimum_yyy_precision",
    "minimum_full_name_precision",
    "maximum_error_auto_save_rate",
)
PENDING_LABELS = {"", "待确认", "其他", "未知", "其他/待确认"}


def canonical_json(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def canonical_sha256(value: object) -> str | None:
    try:
        encoded = canonical_json(value).encode("utf-8")
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(encoded).hexdigest()


def policy_sha256(policy: object) -> str | None:
    return canonical_sha256(policy) if isinstance(policy, dict) else None


def _reportable_value(value: object) -> object:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        if math.isnan(value):
            return "NaN"
        return "Infinity" if value > 0 else "-Infinity"
    if isinstance(value, dict):
        return {str(key): _reportable_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_reportable_value(item) for item in value]
    return f"<invalid:{type(value).__name__}>"


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_unit_rate(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
        and 0.0 <= float(value) <= 1.0
    )


def _validate_policy(policy: object) -> list[str]:
    if not isinstance(policy, dict):
        return ["policy:not_object"]

    errors = [f"policy:missing:{field}" for field in POLICY_FIELDS if field not in policy]
    try:
        canonical_json(policy)
    except (TypeError, ValueError):
        errors.append("policy:not_canonical_json")
    if policy.get("policy_version") != SUPPORTED_POLICY_VERSION:
        errors.append("policy:unknown_version")
    for field in POLICY_COUNT_FIELDS:
        if field in policy and not _is_positive_int(policy[field]):
            errors.append(f"policy:invalid:{field}")
    for field in POLICY_RATE_FIELDS:
        if field in policy and not _is_unit_rate(policy[field]):
            errors.append(f"policy:invalid:{field}")

    scope = policy.get("policy_scope")
    reviewer = policy.get("reviewed_by")
    if scope == "test":
        review_valid = reviewer == "test-fixture"
    elif scope == "production":
        review_valid = reviewer == "00"
    else:
        review_valid = False
    if not review_valid:
        errors.append("policy:invalid:review_metadata")
    if not isinstance(policy.get("policy_id"), str) or not policy.get("policy_id", "").strip():
        errors.append("policy:invalid:policy_id")
    return sorted(set(errors))


def _validated_prefixes(gold_set: dict) -> tuple[dict[str, dict], list[str]]:
    raw_prefixes = gold_set.get("page_name_prefixes")
    if not isinstance(raw_prefixes, list):
        return {}, ["gold:invalid_prefixes"]

    prefixes: dict[str, dict] = {}
    names: set[str] = set()
    errors: list[str] = []
    for index, item in enumerate(raw_prefixes):
        if not isinstance(item, dict):
            errors.append(f"gold:invalid_prefix:{index}:not_object")
            continue
        prefix_id = item.get("id")
        name = item.get("name")
        allow_without_suffix = item.get("allow_without_suffix")
        if (
            not isinstance(prefix_id, str)
            or not prefix_id.strip()
            or not isinstance(name, str)
            or not isinstance(allow_without_suffix, bool)
        ):
            errors.append(f"gold:invalid_prefix:{index}:incomplete")
            continue
        prefix_id = prefix_id.strip()
        name = name.strip()
        if name in PENDING_LABELS or "-" in name:
            errors.append(f"gold:invalid_prefix:{index}:invalid_name")
            continue
        if prefix_id in prefixes or name in names:
            errors.append(f"gold:invalid_prefix:{index}:duplicate")
            continue
        prefixes[prefix_id] = {
            "id": prefix_id,
            "name": name,
            "allow_without_suffix": allow_without_suffix,
        }
        names.add(name)
    if not prefixes:
        errors.append("gold:invalid_prefixes")
    return prefixes, sorted(set(errors))


def _classification_matches_prefix(classification: object, prefix: dict) -> bool:
    if not isinstance(classification, dict):
        return False
    for field in ("prefix_id", "prefix", "suffix", "label"):
        if not isinstance(classification.get(field), str):
            return False
    prefix_id = classification["prefix_id"].strip()
    prefix_name = classification["prefix"].strip()
    suffix = classification["suffix"].strip()
    label = classification["label"].strip()
    if prefix_id != prefix["id"] or prefix_name != prefix["name"] or label in PENDING_LABELS:
        return False
    if prefix["allow_without_suffix"]:
        return suffix == "" and label == prefix["name"]
    return bool(suffix) and suffix not in PENDING_LABELS and label == f"{prefix['name']}-{suffix}"


def _validate_gold_set(gold_set: object) -> tuple[list[dict], dict[str, dict], str | None, int, list[str]]:
    if not isinstance(gold_set, dict):
        return [], {}, None, 0, ["gold:not_object"]

    errors: list[str] = []
    if gold_set.get("schema_version") != GOLD_SCHEMA_VERSION:
        errors.append("gold:unknown_schema_version")
    dataset_id = gold_set.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        errors.append("gold:invalid_dataset_id")
        dataset_id = None
    else:
        dataset_id = dataset_id.strip()

    prefixes, prefix_errors = _validated_prefixes(gold_set)
    errors.extend(prefix_errors)
    raw_samples = gold_set.get("samples")
    if not isinstance(raw_samples, list):
        errors.append("gold:invalid_samples")
        return [], prefixes, dataset_id, 0, sorted(set(errors))

    samples: list[dict] = []
    seen_ids: set[str] = set()
    rejected = 0
    for index, sample in enumerate(raw_samples):
        if not isinstance(sample, dict):
            rejected += 1
            errors.append(f"gold:invalid_sample:index-{index}:unstructured")
            continue
        sample_id = sample.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id.strip():
            rejected += 1
            errors.append(f"gold:invalid_sample:index-{index}:invalid_id")
            continue
        sample_id = sample_id.strip()
        if sample_id in seen_ids:
            rejected += 1
            errors.append(f"gold:invalid_sample:{sample_id}:duplicate")
            continue
        seen_ids.add(sample_id)
        classification = sample.get("classification")
        if sample.get("manual_classification") is not True or not isinstance(classification, dict) or classification.get("source") != "manual":
            rejected += 1
            errors.append(f"gold:invalid_sample:{sample_id}:not_manual")
            continue
        if "classification_candidate" in sample:
            rejected += 1
            errors.append(f"gold:invalid_sample:{sample_id}:contains_candidate")
            continue
        target_state = sample.get("target_state")
        if not isinstance(target_state, dict) or not isinstance(target_state.get("manual_classification"), bool):
            rejected += 1
            errors.append(f"gold:invalid_sample:{sample_id}:invalid_target_state")
            continue
        prefix_id = classification.get("prefix_id")
        prefix = prefixes.get(str(prefix_id).strip()) if isinstance(prefix_id, str) else None
        if prefix is None or not _classification_matches_prefix(classification, prefix):
            rejected += 1
            errors.append(f"gold:invalid_sample:{sample_id}:invalid_name")
            continue
        samples.append({
            "sample_id": sample_id,
            "classification": {
                "prefix_id": classification["prefix_id"].strip(),
                "prefix": classification["prefix"].strip(),
                "suffix": classification["suffix"].strip(),
                "label": classification["label"].strip(),
            },
            "target_manual_classification": target_state["manual_classification"],
        })
    return samples, prefixes, dataset_id, rejected, sorted(set(errors))


def _valid_prediction_classification(classification: object, prefixes: dict[str, dict]) -> tuple[dict | None, str | None]:
    if not isinstance(classification, dict):
        return None, "unstructured_classification"
    if any(field not in classification for field in ("prefix_id", "suffix", "label")):
        return None, "incomplete_classification"
    if any(not isinstance(classification.get(field), str) for field in ("prefix_id", "suffix", "label")):
        return None, "incomplete_classification"

    prefix_id = classification["prefix_id"].strip()
    suffix = classification["suffix"].strip()
    label = classification["label"].strip()
    prefix = prefixes.get(prefix_id)
    if prefix is None:
        return None, "unknown_xxx"
    if prefix["allow_without_suffix"]:
        valid = suffix == "" and label == prefix["name"]
    else:
        if suffix in PENDING_LABELS:
            return None, "reserved_yyy"
        valid = bool(suffix) and label == f"{prefix['name']}-{suffix}"
    if not valid:
        return None, "incomplete_classification"
    return {"prefix_id": prefix_id, "suffix": suffix, "label": label}, None


def _normalize_predictions(
    predictions: object,
    samples: list[dict],
    prefixes: dict[str, dict],
    dataset_id: str | None,
) -> tuple[dict[str, dict], int, list[str]]:
    errors: list[str] = []
    raw_predictions: list[object] = []
    if not isinstance(predictions, dict):
        errors.append("predictions:not_object")
    else:
        if predictions.get("schema_version") != PREDICTIONS_SCHEMA_VERSION:
            errors.append("predictions:unknown_schema_version")
        if predictions.get("gold_dataset_id") != dataset_id:
            errors.append("predictions:dataset_mismatch")
        value = predictions.get("predictions")
        if isinstance(value, list):
            raw_predictions = value
        else:
            errors.append("predictions:invalid_items")

    by_id: dict[str, dict] = {}
    duplicate_ids: set[str] = set()
    for index, item in enumerate(raw_predictions):
        if not isinstance(item, dict):
            errors.append(f"prediction:index-{index}:unstructured")
            continue
        sample_id = item.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id.strip():
            errors.append(f"prediction:index-{index}:invalid_id")
            continue
        sample_id = sample_id.strip()
        if sample_id in by_id:
            duplicate_ids.add(sample_id)
            errors.append(f"prediction:{sample_id}:duplicate")
            continue
        by_id[sample_id] = item

    sample_ids = {sample["sample_id"] for sample in samples}
    for sample_id in sorted(set(by_id) - sample_ids):
        errors.append(f"prediction:{sample_id}:extra")

    normalized: dict[str, dict] = {}
    override_attempt_count = 0
    for sample in samples:
        sample_id = sample["sample_id"]
        item = by_id.get(sample_id)
        if item is None:
            errors.append(f"prediction:{sample_id}:missing")
            normalized[sample_id] = {"decision": "pending"}
            continue
        if sample_id in duplicate_ids:
            normalized[sample_id] = {"decision": "pending"}
            continue
        decision = item.get("decision")
        if decision == "pending":
            normalized[sample_id] = {"decision": "pending"}
            continue
        if decision != "auto-save":
            errors.append(f"prediction:{sample_id}:invalid_decision")
            normalized[sample_id] = {"decision": "pending"}
            continue
        if sample["target_manual_classification"]:
            override_attempt_count += 1
            errors.append(f"prediction:{sample_id}:manual_override_attempt")
            normalized[sample_id] = {"decision": "pending"}
            continue
        classification, reason = _valid_prediction_classification(item.get("classification"), prefixes)
        if classification is None:
            errors.append(f"prediction:{sample_id}:{reason}")
            normalized[sample_id] = {"decision": "pending"}
            continue
        normalized[sample_id] = {"decision": "auto-save", "classification": classification}
    return normalized, override_attempt_count, sorted(set(errors))


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 12) if denominator else None


def _compute_metrics(
    samples: list[dict],
    normalized: dict[str, dict],
    override_attempt_count: int,
    rejected_gold_count: int,
) -> dict:
    auto_predictions = [
        (sample, normalized.get(sample["sample_id"], {"decision": "pending"}))
        for sample in samples
        if normalized.get(sample["sample_id"], {}).get("decision") == "auto-save"
    ]
    sample_count = len(samples)
    auto_save_count = len(auto_predictions)
    pending_count = sample_count - auto_save_count
    correct_xxx = sum(
        prediction["classification"]["prefix_id"] == sample["classification"]["prefix_id"]
        for sample, prediction in auto_predictions
    )
    correct_yyy = sum(
        prediction["classification"]["suffix"] == sample["classification"]["suffix"]
        for sample, prediction in auto_predictions
    )
    correct_full = sum(
        prediction["classification"]["label"] == sample["classification"]["label"]
        for sample, prediction in auto_predictions
    )
    incorrect = auto_save_count - correct_full
    return {
        "sample_count": sample_count,
        "auto_save_count": auto_save_count,
        "pending_count": pending_count,
        "correct_xxx_count": correct_xxx,
        "correct_yyy_count": correct_yyy,
        "correct_full_name_count": correct_full,
        "incorrect_auto_save_count": incorrect,
        "manual_classification_override_attempt_count": override_attempt_count,
        "rejected_gold_sample_count": rejected_gold_count,
        "xxx_precision": _ratio(correct_xxx, auto_save_count),
        "yyy_precision": _ratio(correct_yyy, auto_save_count),
        "full_name_precision": _ratio(correct_full, auto_save_count),
        "auto_save_coverage": _ratio(auto_save_count, sample_count),
        "error_auto_save_rate": _ratio(incorrect, auto_save_count),
        "pending_rate": _ratio(pending_count, sample_count),
        "manual_classification_override_risk": _ratio(override_attempt_count, sample_count),
    }


def _apply_metric_gates(metrics: dict, policy: dict | None) -> list[str]:
    failures: list[str] = []
    if metrics["sample_count"] == 0:
        failures.append("gate:zero_gold_denominator")
    if metrics["auto_save_count"] == 0:
        failures.append("gate:zero_auto_save_denominator")
    if metrics["manual_classification_override_attempt_count"]:
        failures.append("gate:manual_override_risk")
    if policy is None:
        return failures

    if metrics["sample_count"] < policy["minimum_gold_sample_count"]:
        failures.append("gate:insufficient_gold_samples")
    if metrics["auto_save_count"] < policy["minimum_auto_save_sample_count"]:
        failures.append("gate:insufficient_auto_save_samples")
    comparisons = (
        ("correct_xxx_count", "minimum_xxx_precision", "gate:xxx_precision"),
        ("correct_yyy_count", "minimum_yyy_precision", "gate:yyy_precision"),
        ("correct_full_name_count", "minimum_full_name_precision", "gate:full_name_precision"),
    )
    auto_save_count = metrics["auto_save_count"]
    for count_name, threshold_name, failure in comparisons:
        if auto_save_count and Fraction(metrics[count_name], auto_save_count) < Fraction(str(policy[threshold_name])):
            failures.append(failure)
    if (
        auto_save_count
        and Fraction(metrics["incorrect_auto_save_count"], auto_save_count)
        > Fraction(str(policy["maximum_error_auto_save_rate"]))
    ):
        failures.append("gate:error_auto_save_rate")
    return failures


def evaluate_page_recognition(gold_set: object, predictions: object, policy: object) -> dict:
    policy_errors = _validate_policy(policy)
    gold_hash = canonical_sha256(gold_set)
    predictions_hash = canonical_sha256(predictions)
    canonical_errors: list[str] = []
    if gold_hash is None:
        canonical_errors.append("gold:not_canonical_json")
    if predictions_hash is None:
        canonical_errors.append("predictions:not_canonical_json")
    samples, prefixes, dataset_id, rejected_gold_count, gold_errors = _validate_gold_set(gold_set)
    normalized, override_attempt_count, prediction_errors = _normalize_predictions(
        predictions,
        samples,
        prefixes,
        dataset_id,
    )
    metrics = _compute_metrics(samples, normalized, override_attempt_count, rejected_gold_count)
    hard_failures = sorted(set(policy_errors + canonical_errors + gold_errors + prediction_errors))
    validated_policy = policy if isinstance(policy, dict) and not policy_errors else None
    gate_failures = _apply_metric_gates(metrics, validated_policy)
    if hard_failures:
        gate_failures.append("gate:hard_failures_present")
    gate_failures = sorted(set(gate_failures))
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "gate_passed": not hard_failures and not gate_failures,
        "automatic_saving_enabled": False,
        "policy": _reportable_value(policy),
        "policy_version": policy.get("policy_version") if isinstance(policy, dict) else None,
        "policy_sha256": policy_sha256(policy),
        "gold_dataset_id": dataset_id,
        "gold_sha256": gold_hash,
        "predictions_sha256": predictions_hash,
        "metrics": metrics,
        "hard_failures": hard_failures,
        "gate_failures": gate_failures,
    }


def _structured_predictions_document(gold_set: object, structured: object) -> tuple[dict, list[str], str | None, str | None]:
    errors: list[str] = []
    recognition = structured
    if isinstance(structured, dict) and isinstance(structured.get("page_name_recognition"), dict):
        recognition = structured["page_name_recognition"]
    if not isinstance(recognition, dict):
        errors.append("structured:not_object")
        recognition = {}

    version = recognition.get("version") or recognition.get("recognition_version")
    if version != "page-structure-v1":
        errors.append("structured:unknown_version")
    batch_id = recognition.get("batch_id")
    if not isinstance(batch_id, str) or not batch_id.strip():
        errors.append("structured:missing_batch_id")
        batch_id = None
    else:
        batch_id = batch_id.strip()
    input_sha256 = recognition.get("input_sha256")
    if not isinstance(input_sha256, str) or len(input_sha256) != 64 or any(char not in "0123456789abcdef" for char in input_sha256.lower()):
        errors.append("structured:invalid_input_sha256")
        input_sha256 = None
    if recognition.get("automatic_saving_enabled") is not False:
        errors.append("structured:automatic_saving_enabled")

    predictions: list[dict] = []
    emitted_ids: set[str] = set()
    decisions = recognition.get("decisions")
    if not isinstance(decisions, list):
        errors.append("structured:invalid_decisions")
        decisions = []
    for index, decision in enumerate(decisions):
        if not isinstance(decision, dict):
            errors.append(f"structured:decision-index-{index}:unstructured")
            continue
        sample_id = decision.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id.strip():
            errors.append(f"structured:decision-index-{index}:missing_sample_id")
            continue
        sample_id = sample_id.strip()
        emitted_ids.add(sample_id)
        if decision.get("decision") == "pending":
            predictions.append({"sample_id": sample_id, "decision": "pending", "reason": decision.get("reason") or "结构化识别待确认"})
            continue
        if decision.get("decision") != "auto-save":
            errors.append(f"structured:{sample_id}:invalid_decision")
            predictions.append({"sample_id": sample_id, "decision": "pending", "reason": "结构化识别结果不完整"})
            continue
        decision_errors: list[str] = []
        if not isinstance(decision.get("source"), str) or not decision.get("source", "").strip():
            decision_errors.append(f"structured:{sample_id}:missing_source")
        evidence = decision.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            decision_errors.append(f"structured:{sample_id}:missing_evidence")
        classification = decision.get("classification")
        if not isinstance(classification, dict):
            decision_errors.append(f"structured:{sample_id}:missing_classification")
        else:
            has_persisted_full_name = any(
                isinstance(item, dict)
                and item.get("kind") == "persisted-full-name"
                and item.get("value") == classification.get("label")
                for item in evidence or []
            )
            if not has_persisted_full_name:
                decision_errors.append(f"structured:{sample_id}:missing_persisted_full_name")
        errors.extend(decision_errors)
        if decision_errors:
            predictions.append({"sample_id": sample_id, "decision": "pending", "reason": "结构化识别结果不完整"})
        else:
            predictions.append({
                "sample_id": sample_id,
                "decision": "auto-save",
                "classification": copy.deepcopy(classification),
            })

    groups = recognition.get("groups")
    if not isinstance(groups, list):
        errors.append("structured:invalid_groups")
        groups = []
    for index, group in enumerate(groups):
        if not isinstance(group, dict):
            errors.append(f"structured:group-index-{index}:unstructured")
            continue
        sample_ids = group.get("sample_ids")
        if not isinstance(sample_ids, list):
            errors.append(f"structured:group-index-{index}:missing_sample_ids")
            continue
        for raw_sample_id in sample_ids:
            if not isinstance(raw_sample_id, str) or not raw_sample_id.strip():
                errors.append(f"structured:group-index-{index}:invalid_sample_id")
                continue
            sample_id = raw_sample_id.strip()
            if sample_id in emitted_ids:
                continue
            emitted_ids.add(sample_id)
            predictions.append({"sample_id": sample_id, "decision": "pending", "reason": f"pending_group:{group.get('group_id') or index}"})

    gold_ids = {
        sample.get("sample_id")
        for sample in (gold_set.get("samples") if isinstance(gold_set, dict) else [])
        if isinstance(sample, dict) and isinstance(sample.get("sample_id"), str)
    }
    for sample_id in sorted(gold_ids - emitted_ids):
        errors.append(f"structured:{sample_id}:missing_decision")
        predictions.append({"sample_id": sample_id, "decision": "pending", "reason": "结构化识别结果缺失"})

    return {
        "schema_version": PREDICTIONS_SCHEMA_VERSION,
        "gold_dataset_id": gold_set.get("dataset_id") if isinstance(gold_set, dict) else None,
        "predictions": predictions,
    }, sorted(set(errors)), batch_id, input_sha256


def evaluate_structured_page_predictions(gold_set: object, project: object, policy: object) -> dict:
    """Evaluate structured page recognition without enabling automatic saving."""
    predictions, structured_errors, batch_id, input_sha256 = _structured_predictions_document(gold_set, project)
    report = evaluate_page_recognition(gold_set, predictions, policy)
    if structured_errors:
        report["hard_failures"] = sorted(set(report["hard_failures"] + structured_errors))
        report["gate_failures"] = sorted(set(report["gate_failures"] + ["gate:hard_failures_present"]))
        report["gate_passed"] = False
    report["structured_batch_id"] = batch_id
    report["structured_input_sha256"] = input_sha256
    report["automatic_saving_enabled"] = False
    return report


def _input_failure_report(
    policy: object,
    errors: Iterable[str],
    gold_set: object = None,
    predictions: object = None,
) -> dict:
    metrics = _compute_metrics([], {}, 0, 0)
    hard_failures = sorted(set(errors) | set(_validate_policy(policy)))
    gold_invalid = any(error.startswith("input:gold:") for error in hard_failures)
    predictions_invalid = any(error.startswith("input:predictions:") for error in hard_failures)
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "gate_passed": False,
        "automatic_saving_enabled": False,
        "policy": _reportable_value(policy),
        "policy_version": policy.get("policy_version") if isinstance(policy, dict) else None,
        "policy_sha256": policy_sha256(policy),
        "gold_dataset_id": None,
        "gold_sha256": None if gold_invalid else canonical_sha256(gold_set),
        "predictions_sha256": None if predictions_invalid else canonical_sha256(predictions),
        "metrics": metrics,
        "hard_failures": hard_failures,
        "gate_failures": [
            "gate:hard_failures_present",
            "gate:zero_auto_save_denominator",
            "gate:zero_gold_denominator",
        ],
    }


def _load_json(path: str | Path, label: str) -> tuple[object | None, str | None]:
    try:
        return json.loads(
            Path(path).read_text(encoding="utf-8"),
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
        ), None
    except OSError:
        return None, f"input:{label}:read_error"
    except (json.JSONDecodeError, ValueError):
        return None, f"input:{label}:invalid_json"


def evaluate_page_recognition_files(
    gold_path: str | Path,
    predictions_path: str | Path,
    policy_path: str | Path,
) -> dict:
    gold_set, gold_error = _load_json(gold_path, "gold")
    predictions, predictions_error = _load_json(predictions_path, "predictions")
    policy, policy_error = _load_json(policy_path, "policy")
    input_errors = [error for error in (gold_error, predictions_error, policy_error) if error]
    if input_errors:
        return _input_failure_report(policy, input_errors, gold_set, predictions)
    return evaluate_page_recognition(gold_set, predictions, policy)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate controlled page-recognition predictions.")
    parser.add_argument("--gold", required=True, help="Path to the manual-only golden set JSON.")
    parser.add_argument("--predictions", required=True, help="Path to prediction decisions JSON.")
    parser.add_argument("--policy", required=True, help="Path to an explicit reviewed policy JSON.")
    args = parser.parse_args(argv)
    report = evaluate_page_recognition_files(args.gold, args.predictions, args.policy)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
    return 0 if report["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
