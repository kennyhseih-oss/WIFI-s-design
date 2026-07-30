import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from page_recognition_evaluation import (
    evaluate_page_recognition,
    evaluate_page_recognition_files,
    evaluate_structured_page_predictions,
    main,
    policy_sha256,
)


FIXTURE_DIR = Path(__file__).parent / "test_fixtures" / "page_recognition_evaluation"


def load_fixture(name):
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def structured_fixture():
    return {
        "version": "page-structure-v1",
        "batch_id": "page-structure-test-batch",
        "input_sha256": "a" * 64,
        "automatic_saving_enabled": False,
        "decisions": [
            {
                "sample_id": "gold-001",
                "decision": "auto-save",
                "classification": {
                    "prefix_id": "story",
                    "suffix": "空间定位",
                    "label": "故事线-空间定位",
                },
                "source": "system-structured",
                "evidence": [{"kind": "persisted-full-name", "value": "故事线-空间定位"}],
            },
            {
                "sample_id": "gold-003",
                "decision": "auto-save",
                "classification": {
                    "prefix_id": "render-page",
                    "suffix": "",
                    "label": "效果图页",
                },
                "source": "system-structured",
                "evidence": [{"kind": "persisted-full-name", "value": "效果图页"}],
            },
        ],
        "groups": [
            {"group_id": "pending-2", "sample_ids": ["gold-002"]},
            {"group_id": "pending-4", "sample_ids": ["gold-004"]},
        ],
    }


class PageRecognitionEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.gold_set = load_fixture("golden-set.json")
        self.predictions = load_fixture("predictions.json")
        self.policy = load_fixture("test-policy.json")

    def evaluate(self, *, gold_set=None, predictions=None, policy=None):
        return evaluate_page_recognition(
            self.gold_set if gold_set is None else gold_set,
            self.predictions if predictions is None else predictions,
            self.policy if policy is None else policy,
        )

    def test_sanitized_fixture_reports_all_metrics_and_keeps_auto_save_disabled(self):
        report = self.evaluate()

        self.assertTrue(report["gate_passed"])
        self.assertFalse(report["automatic_saving_enabled"])
        self.assertEqual(report["policy"], self.policy)
        self.assertEqual(report["policy_version"], "page-recognition-policy/v1")
        self.assertEqual(report["policy_sha256"], policy_sha256(self.policy))
        self.assertEqual(report["gold_dataset_id"], "sanitized-unit-fixture")
        self.assertEqual(report["metrics"], {
            "sample_count": 4,
            "auto_save_count": 2,
            "pending_count": 2,
            "correct_xxx_count": 2,
            "correct_yyy_count": 2,
            "correct_full_name_count": 2,
            "incorrect_auto_save_count": 0,
            "manual_classification_override_attempt_count": 0,
            "rejected_gold_sample_count": 0,
            "xxx_precision": 1.0,
            "yyy_precision": 1.0,
            "full_name_precision": 1.0,
            "auto_save_coverage": 0.5,
            "error_auto_save_rate": 0.0,
            "pending_rate": 0.5,
            "manual_classification_override_risk": 0.0,
        })
        self.assertEqual(report["hard_failures"], [])
        self.assertEqual(report["gate_failures"], [])

    def test_gold_rejects_every_non_manual_source(self):
        for source in ("system-candidate", "controlled", "memory", "memory-label", "system-auto"):
            with self.subTest(source=source):
                gold_set = copy.deepcopy(self.gold_set)
                gold_set["samples"][0]["classification"]["source"] = source

                report = self.evaluate(gold_set=gold_set)

                self.assertFalse(report["gate_passed"])
                self.assertEqual(report["metrics"]["sample_count"], 3)
                self.assertEqual(report["metrics"]["rejected_gold_sample_count"], 1)
                self.assertIn("gold:invalid_sample:gold-001:not_manual", report["hard_failures"])

    def test_gold_rejects_candidate_pending_and_incomplete_records(self):
        cases = []
        with_candidate = copy.deepcopy(self.gold_set)
        with_candidate["samples"][0]["classification_candidate"] = {"source": "system-candidate"}
        cases.append(("candidate", with_candidate, "contains_candidate"))
        pending = copy.deepcopy(self.gold_set)
        pending["samples"][0]["classification"]["label"] = "待确认"
        cases.append(("pending", pending, "invalid_name"))
        incomplete = copy.deepcopy(self.gold_set)
        incomplete["samples"][0]["classification"].pop("suffix")
        cases.append(("incomplete", incomplete, "invalid_name"))

        for name, gold_set, reason in cases:
            with self.subTest(name=name):
                report = self.evaluate(gold_set=gold_set)
                self.assertFalse(report["gate_passed"])
                self.assertIn(f"gold:invalid_sample:gold-001:{reason}", report["hard_failures"])

    def test_policy_missing_invalid_or_unknown_fields_fails_without_defaults(self):
        cases = []
        missing = copy.deepcopy(self.policy)
        missing.pop("minimum_full_name_precision")
        cases.append(("missing", missing, "policy:missing:minimum_full_name_precision"))
        invalid = copy.deepcopy(self.policy)
        invalid["minimum_gold_sample_count"] = True
        cases.append(("invalid", invalid, "policy:invalid:minimum_gold_sample_count"))
        unknown = copy.deepcopy(self.policy)
        unknown["policy_version"] = "page-recognition-policy/v999"
        cases.append(("unknown", unknown, "policy:unknown_version"))

        for name, policy, expected in cases:
            with self.subTest(name=name):
                report = self.evaluate(policy=policy)
                self.assertFalse(report["gate_passed"])
                self.assertIn(expected, report["hard_failures"])

    def test_policy_scope_requires_explicit_test_or_00_review_metadata(self):
        production = copy.deepcopy(self.policy)
        production["policy_scope"] = "production"
        production["reviewed_by"] = "test-fixture"

        report = self.evaluate(policy=production)

        self.assertFalse(report["gate_passed"])
        self.assertIn("policy:invalid:review_metadata", report["hard_failures"])

    def test_zero_auto_save_denominator_and_insufficient_samples_fail(self):
        predictions = copy.deepcopy(self.predictions)
        for prediction in predictions["predictions"]:
            prediction["decision"] = "pending"
            prediction.pop("classification", None)
        policy = copy.deepcopy(self.policy)
        policy["minimum_gold_sample_count"] = 5

        report = self.evaluate(predictions=predictions, policy=policy)

        self.assertFalse(report["gate_passed"])
        self.assertIsNone(report["metrics"]["xxx_precision"])
        self.assertIsNone(report["metrics"]["yyy_precision"])
        self.assertIsNone(report["metrics"]["full_name_precision"])
        self.assertIsNone(report["metrics"]["error_auto_save_rate"])
        self.assertIn("gate:insufficient_gold_samples", report["gate_failures"])
        self.assertIn("gate:insufficient_auto_save_samples", report["gate_failures"])
        self.assertIn("gate:zero_auto_save_denominator", report["gate_failures"])

    def test_xxx_yyy_and_full_name_precision_are_independent(self):
        wrong_xxx = copy.deepcopy(self.predictions)
        wrong_xxx["predictions"][0]["classification"] = {
            "prefix_id": "soft-furnishing-board",
            "suffix": "空间定位",
            "label": "软装方案拼贴-空间定位",
        }
        xxx_report = self.evaluate(predictions=wrong_xxx)
        self.assertEqual(xxx_report["metrics"]["xxx_precision"], 0.5)
        self.assertEqual(xxx_report["metrics"]["yyy_precision"], 1.0)
        self.assertEqual(xxx_report["metrics"]["full_name_precision"], 0.5)
        self.assertEqual(xxx_report["metrics"]["error_auto_save_rate"], 0.5)
        self.assertFalse(xxx_report["gate_passed"])

        wrong_yyy = copy.deepcopy(self.predictions)
        wrong_yyy["predictions"][0]["classification"] = {
            "prefix_id": "story",
            "suffix": "人物解析",
            "label": "故事线-人物解析",
        }
        yyy_report = self.evaluate(predictions=wrong_yyy)
        self.assertEqual(yyy_report["metrics"]["xxx_precision"], 1.0)
        self.assertEqual(yyy_report["metrics"]["yyy_precision"], 0.5)
        self.assertEqual(yyy_report["metrics"]["full_name_precision"], 0.5)
        self.assertFalse(yyy_report["gate_passed"])

    def test_unknown_incomplete_and_unstructured_auto_save_results_fail_closed(self):
        cases = []
        unknown = copy.deepcopy(self.predictions)
        unknown["predictions"][0]["classification"]["prefix_id"] = "system-created"
        cases.append(("unknown", unknown, "prediction:gold-001:unknown_xxx"))
        incomplete = copy.deepcopy(self.predictions)
        incomplete["predictions"][0]["classification"].pop("suffix")
        cases.append(("incomplete", incomplete, "prediction:gold-001:incomplete_classification"))
        unstructured = copy.deepcopy(self.predictions)
        unstructured["predictions"][0]["classification"] = "模型输出不是 JSON 对象"
        cases.append(("unstructured", unstructured, "prediction:gold-001:unstructured_classification"))

        for name, predictions, expected in cases:
            with self.subTest(name=name):
                report = self.evaluate(predictions=predictions)
                self.assertFalse(report["gate_passed"])
                self.assertEqual(report["metrics"]["auto_save_count"], 1)
                self.assertEqual(report["metrics"]["pending_count"], 3)
                self.assertIn(expected, report["hard_failures"])

    def test_missing_duplicate_and_extra_predictions_fail_closed(self):
        predictions = copy.deepcopy(self.predictions)
        predictions["predictions"].pop()
        predictions["predictions"].append(copy.deepcopy(predictions["predictions"][0]))
        predictions["predictions"].append({
            "sample_id": "not-in-gold",
            "decision": "pending",
        })

        report = self.evaluate(predictions=predictions)

        self.assertFalse(report["gate_passed"])
        self.assertIn("prediction:gold-001:duplicate", report["hard_failures"])
        self.assertIn("prediction:gold-004:missing", report["hard_failures"])
        self.assertIn("prediction:not-in-gold:extra", report["hard_failures"])

    def test_manual_override_attempt_is_forced_pending_and_is_a_hard_gate(self):
        gold_set = copy.deepcopy(self.gold_set)
        gold_set["samples"][0]["target_state"]["manual_classification"] = True
        predictions = copy.deepcopy(self.predictions)

        report = self.evaluate(gold_set=gold_set, predictions=predictions)

        self.assertFalse(report["gate_passed"])
        self.assertEqual(report["metrics"]["auto_save_count"], 1)
        self.assertEqual(report["metrics"]["pending_count"], 3)
        self.assertEqual(report["metrics"]["manual_classification_override_attempt_count"], 1)
        self.assertEqual(report["metrics"]["manual_classification_override_risk"], 0.25)
        self.assertIn("prediction:gold-001:manual_override_attempt", report["hard_failures"])
        self.assertIn("gate:manual_override_risk", report["gate_failures"])

    def test_manual_protection_comes_from_trusted_gold_target_state(self):
        gold_set = copy.deepcopy(self.gold_set)
        for sample in gold_set["samples"]:
            sample["target_state"] = {"manual_classification": sample["sample_id"] == "gold-001"}
        predictions = copy.deepcopy(self.predictions)
        predictions["predictions"][0]["target_manual_classification"] = False

        report = self.evaluate(gold_set=gold_set, predictions=predictions)

        self.assertFalse(report["gate_passed"])
        self.assertEqual(report["metrics"]["manual_classification_override_attempt_count"], 1)
        self.assertEqual(report["metrics"]["manual_classification_override_risk"], 0.25)
        self.assertIn("prediction:gold-001:manual_override_attempt", report["hard_failures"])

    def test_report_hashes_complete_gold_and_predictions_not_only_dataset_id(self):
        report = self.evaluate()
        self.assertIn("gold_sha256", report)
        self.assertIn("predictions_sha256", report)
        self.assertEqual(len(report["gold_sha256"]), 64)
        self.assertEqual(len(report["predictions_sha256"]), 64)
        self.assertEqual(report["gold_dataset_id"], "sanitized-unit-fixture")

        changed_gold = copy.deepcopy(self.gold_set)
        changed_gold["fixture_variant"] = "same-id-different-gold"
        changed_predictions = copy.deepcopy(self.predictions)
        changed_predictions["predictions"][1]["reason"] = "相同 ID 下的不同预测内容"
        reordered_gold = dict(reversed(list(self.gold_set.items())))
        reordered_predictions = dict(reversed(list(self.predictions.items())))

        self.assertNotEqual(self.evaluate(gold_set=changed_gold)["gold_sha256"], report["gold_sha256"])
        self.assertNotEqual(
            self.evaluate(predictions=changed_predictions)["predictions_sha256"],
            report["predictions_sha256"],
        )
        self.assertEqual(self.evaluate(gold_set=reordered_gold)["gold_sha256"], report["gold_sha256"])
        self.assertEqual(
            self.evaluate(predictions=reordered_predictions)["predictions_sha256"],
            report["predictions_sha256"],
        )

    def test_gate_uses_raw_fraction_instead_of_rounded_display_precision(self):
        predictions = copy.deepcopy(self.predictions)
        predictions["predictions"][1] = {
            "sample_id": "gold-002",
            "decision": "auto-save",
            "classification": {
                "prefix_id": "story",
                "suffix": "客厅",
                "label": "故事线-客厅",
            },
        }
        policy = copy.deepcopy(self.policy)
        policy.update({
            "minimum_auto_save_sample_count": 3,
            "minimum_xxx_precision": 0.6666666666668,
            "minimum_yyy_precision": 0.0,
            "minimum_full_name_precision": 0.0,
            "maximum_error_auto_save_rate": 1.0,
        })

        report = self.evaluate(predictions=predictions, policy=policy)

        self.assertEqual(report["metrics"]["xxx_precision"], 0.666666666667)
        self.assertFalse(report["gate_passed"])
        self.assertIn("gate:xxx_precision", report["gate_failures"])

    def test_gold_prefix_registry_rejects_empty_reserved_and_hyphenated_xxx(self):
        for name in ("", "待确认", "故事-线"):
            with self.subTest(name=name):
                gold_set = copy.deepcopy(self.gold_set)
                gold_set["page_name_prefixes"][0]["name"] = name
                gold_set["samples"][0]["classification"]["prefix"] = name
                gold_set["samples"][0]["classification"]["label"] = f"{name}-空间定位"

                report = self.evaluate(gold_set=gold_set)

                self.assertFalse(report["gate_passed"])
                self.assertIn("gold:invalid_prefix:0:invalid_name", report["hard_failures"])

    def test_gold_and_prediction_reject_reserved_yyy_values(self):
        gold_set = copy.deepcopy(self.gold_set)
        gold_set["samples"][0]["classification"]["suffix"] = "待确认"
        gold_set["samples"][0]["classification"]["label"] = "故事线-待确认"

        gold_report = self.evaluate(gold_set=gold_set)

        self.assertFalse(gold_report["gate_passed"])
        self.assertIn("gold:invalid_sample:gold-001:invalid_name", gold_report["hard_failures"])

        predictions = copy.deepcopy(self.predictions)
        predictions["predictions"][0]["classification"]["suffix"] = "其他"
        predictions["predictions"][0]["classification"]["label"] = "故事线-其他"

        prediction_report = self.evaluate(predictions=predictions)

        self.assertFalse(prediction_report["gate_passed"])
        self.assertEqual(prediction_report["metrics"]["auto_save_count"], 1)
        self.assertIn("prediction:gold-001:reserved_yyy", prediction_report["hard_failures"])

    def test_policy_hash_is_deterministic_across_key_order(self):
        reordered = dict(reversed(list(self.policy.items())))

        self.assertEqual(policy_sha256(self.policy), policy_sha256(reordered))
        self.assertEqual(len(policy_sha256(self.policy)), 64)

    def test_structured_adapter_converts_decisions_and_groups_with_stable_hashes(self):
        report = evaluate_structured_page_predictions(self.gold_set, structured_fixture(), self.policy)

        self.assertTrue(report["gate_passed"])
        self.assertFalse(report["automatic_saving_enabled"])
        self.assertEqual(report["metrics"]["auto_save_count"], 2)
        self.assertEqual(report["metrics"]["pending_count"], 2)
        self.assertEqual(report["structured_batch_id"], "page-structure-test-batch")
        self.assertEqual(report["structured_input_sha256"], "a" * 64)
        self.assertEqual(len(report["predictions_sha256"]), 64)

    def test_structured_adapter_unknown_full_name_fails_closed(self):
        structured = structured_fixture()
        structured["decisions"][0]["classification"]["suffix"] = "未注册空间"
        structured["decisions"][0]["classification"]["label"] = "故事线-未注册空间"

        report = evaluate_structured_page_predictions(self.gold_set, structured, self.policy)

        self.assertFalse(report["gate_passed"])
        self.assertIn("structured:gold-001:missing_persisted_full_name", report["hard_failures"])
        self.assertFalse(report["automatic_saving_enabled"])

    def test_structured_adapter_incomplete_decision_is_pending_and_hard_failure(self):
        structured = structured_fixture()
        structured["decisions"][0].pop("evidence")

        report = evaluate_structured_page_predictions(self.gold_set, structured, self.policy)

        self.assertFalse(report["gate_passed"])
        self.assertEqual(report["metrics"]["auto_save_count"], 1)
        self.assertIn("structured:gold-001:missing_evidence", report["hard_failures"])
        self.assertFalse(report["automatic_saving_enabled"])

    def test_structured_adapter_missing_policy_and_zero_auto_save_fail_closed(self):
        structured = structured_fixture()
        structured["decisions"] = []
        structured["groups"] = [
            {"group_id": "pending-all", "sample_ids": ["gold-001", "gold-002", "gold-003", "gold-004"]}
        ]

        report = evaluate_structured_page_predictions(self.gold_set, structured, None)

        self.assertFalse(report["gate_passed"])
        self.assertEqual(report["metrics"]["auto_save_count"], 0)
        self.assertIn("gate:zero_auto_save_denominator", report["gate_failures"])
        self.assertIn("policy:not_object", report["hard_failures"])
        self.assertFalse(report["automatic_saving_enabled"])

    def test_non_finite_policy_value_fails_with_a_strict_json_report(self):
        policy = copy.deepcopy(self.policy)
        policy["maximum_error_auto_save_rate"] = float("nan")

        report = self.evaluate(policy=policy)

        self.assertFalse(report["gate_passed"])
        self.assertIn("policy:invalid:maximum_error_auto_save_rate", report["hard_failures"])
        self.assertIn("policy:not_canonical_json", report["hard_failures"])
        self.assertIsNone(report["policy_sha256"])
        self.assertEqual(report["policy"]["maximum_error_auto_save_rate"], "NaN")
        json.dumps(report, ensure_ascii=False, allow_nan=False)

    def test_memory_api_rejects_non_canonical_gold_and_predictions(self):
        for input_name in ("gold", "predictions"):
            for value_name, value in (
                ("nan", float("nan")),
                ("positive_infinity", float("inf")),
                ("negative_infinity", float("-inf")),
            ):
                with self.subTest(input_name=input_name, value=value_name):
                    gold_set = copy.deepcopy(self.gold_set)
                    predictions = copy.deepcopy(self.predictions)
                    target = gold_set if input_name == "gold" else predictions
                    target["non_canonical_probe"] = value

                    report = self.evaluate(gold_set=gold_set, predictions=predictions)

                    self.assertFalse(report["gate_passed"])
                    self.assertFalse(report["automatic_saving_enabled"])
                    self.assertIsNone(report[f"{input_name}_sha256"])
                    self.assertIn(f"{input_name}:not_canonical_json", report["hard_failures"])
                    json.dumps(report, ensure_ascii=False, allow_nan=False)

    def test_file_and_cli_reject_non_canonical_gold_and_predictions_as_invalid_json(self):
        for input_name in ("gold", "predictions"):
            for value_name, value in (
                ("nan", float("nan")),
                ("positive_infinity", float("inf")),
                ("negative_infinity", float("-inf")),
            ):
                with self.subTest(input_name=input_name, value=value_name), tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    paths = {
                        "gold": temp_path / "gold.json",
                        "predictions": temp_path / "predictions.json",
                        "policy": temp_path / "policy.json",
                    }
                    values = {
                        "gold": copy.deepcopy(self.gold_set),
                        "predictions": copy.deepcopy(self.predictions),
                        "policy": copy.deepcopy(self.policy),
                    }
                    values[input_name]["non_canonical_probe"] = value
                    for name, path in paths.items():
                        path.write_text(json.dumps(values[name], ensure_ascii=False), encoding="utf-8")

                    report = evaluate_page_recognition_files(paths["gold"], paths["predictions"], paths["policy"])

                    self.assertFalse(report["gate_passed"])
                    self.assertFalse(report["automatic_saving_enabled"])
                    self.assertIn(f"input:{input_name}:invalid_json", report["hard_failures"])
                    output = io.StringIO()
                    with redirect_stdout(output):
                        exit_code = main([
                            "--gold", str(paths["gold"]),
                            "--predictions", str(paths["predictions"]),
                            "--policy", str(paths["policy"]),
                        ])
                    self.assertEqual(exit_code, 1)
                    self.assertEqual(json.loads(output.getvalue()), report)

    def test_file_runner_and_cli_emit_reproducible_report(self):
        report = evaluate_page_recognition_files(
            FIXTURE_DIR / "golden-set.json",
            FIXTURE_DIR / "predictions.json",
            FIXTURE_DIR / "test-policy.json",
        )
        self.assertTrue(report["gate_passed"])

        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main([
                "--gold", str(FIXTURE_DIR / "golden-set.json"),
                "--predictions", str(FIXTURE_DIR / "predictions.json"),
                "--policy", str(FIXTURE_DIR / "test-policy.json"),
            ])
        cli_report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(cli_report, report)

        with tempfile.TemporaryDirectory() as temp_dir:
            invalid_policy_path = Path(temp_dir) / "invalid-policy.json"
            invalid_policy = copy.deepcopy(self.policy)
            invalid_policy["minimum_auto_save_sample_count"] = 3
            invalid_policy_path.write_text(json.dumps(invalid_policy, ensure_ascii=False), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = main([
                    "--gold", str(FIXTURE_DIR / "golden-set.json"),
                    "--predictions", str(FIXTURE_DIR / "predictions.json"),
                    "--policy", str(invalid_policy_path),
                ])
            self.assertEqual(exit_code, 1)
            self.assertFalse(json.loads(output.getvalue())["gate_passed"])


if __name__ == "__main__":
    unittest.main()
