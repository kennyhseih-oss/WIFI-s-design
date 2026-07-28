import unittest

from llm_control import (
    ALLOWED_OPERATIONS,
    ControlError,
    ControlledMemoryAPI,
    MemoryLayer,
)


class ControlledMemoryAPITests(unittest.TestCase):
    def make_api(self):
        ticks = iter([
            "2026-07-28T01:00:00+00:00",
            "2026-07-28T01:01:00+00:00",
            "2026-07-28T01:02:00+00:00",
        ])
        ids = iter(["system-1", "human-1", "preference-1"])
        return ControlledMemoryAPI(clock=lambda: next(ticks), id_factory=lambda: next(ids))

    def test_only_whitelisted_operations_are_dispatchable(self):
        api = self.make_api()

        self.assertIn("recognize", ALLOWED_OPERATIONS)
        with self.assertRaises(ControlError):
            api.invoke("write_database", {"key": "page:1"})
        with self.assertRaises(ControlError):
            api.invoke("recognize", {"key": "page:1", "path": "C:/secret"})
        with self.assertRaises(ControlError):
            api.invoke("recognize", {"key": "page:1", "auto_save": True})

    def test_recognition_stays_pending_and_never_becomes_confirmed_memory(self):
        api = self.make_api()

        result = api.invoke(
            "recognize",
            {
                "key": "page:1",
                "value": {"label": "效果图页"},
                "confidence": 0.99,
                "evidence": "模型看到了页面标题",
            },
        )

        self.assertEqual(result["status"], "pending_confirmation")
        self.assertEqual(result["memory_layer"], MemoryLayer.SYSTEM_EVIDENCE.value)
        self.assertIsNone(api.resolve("page:1"))
        self.assertEqual(api.records(MemoryLayer.SYSTEM_EVIDENCE), 1)
        self.assertEqual(api.records(MemoryLayer.HUMAN_CONFIRMED), 0)

    def test_user_confirmation_overrides_evidence_and_preference(self):
        api = self.make_api()
        api.invoke(
            "recognize",
            {"key": "asset:1", "value": {"category": "家具"}, "confidence": 0.8},
        )
        api.invoke(
            "set_preference",
            {"key": "asset:1", "value": {"category": "饰品"}},
        )
        confirmed = api.invoke(
            "confirm",
            {
                "key": "asset:1",
                "value": {"category": "灯具"},
                "evidence": "用户在审核台明确选择",
            },
        )

        resolved = api.resolve("asset:1")
        self.assertEqual(confirmed["status"], "confirmed")
        self.assertEqual(resolved["layer"], MemoryLayer.HUMAN_CONFIRMED.value)
        self.assertEqual(resolved["value"], {"category": "灯具"})
        self.assertEqual(api.records(MemoryLayer.SYSTEM_EVIDENCE), 1)
        self.assertEqual(api.records(MemoryLayer.OPERATION_PREFERENCE), 1)

    def test_audit_payload_is_redacted_and_replay_preserves_resolution(self):
        api = self.make_api()
        api.invoke(
            "recognize",
            {
                "key": "asset:secret",
                "value": {"category": "待确认", "api_key": "sk-live-secret"},
                "confidence": 0.1,
                "evidence": {"raw_output": "secret model transcript"},
            },
        )
        api.invoke(
            "confirm",
            {
                "key": "asset:secret",
                "value": {"category": "艺术品"},
                "evidence": "user confirmed",
            },
        )

        audit = api.invoke("replay_audit", {})
        serialized = repr(audit)
        self.assertNotIn("sk-live-secret", serialized)
        self.assertNotIn("secret model transcript", serialized)
        replayed = audit["replayed_resolution"]["asset:secret"]
        self.assertEqual(replayed["value"], {"category": "艺术品"})
        self.assertEqual(replayed["layer"], MemoryLayer.HUMAN_CONFIRMED.value)
        self.assertTrue(all(event["event_id"] for event in audit["events"]))


if __name__ == "__main__":
    unittest.main()
