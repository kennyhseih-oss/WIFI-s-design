"""In-memory control surface for a future LLM operation layer.

This module deliberately has no filesystem, network, model, or application-data
integration. It provides only a small, auditable contract for tests and design
work before a real adapter is approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import copy
import re
import uuid
from typing import Any, Callable


class ControlError(ValueError):
    """Raised when a request falls outside the controlled operation surface."""


class MemoryLayer(str, Enum):
    HUMAN_CONFIRMED = "human_confirmed"
    SYSTEM_EVIDENCE = "system_evidence"
    OPERATION_PREFERENCE = "operation_preference"


ALLOWED_OPERATIONS = frozenset({
    "recognize",
    "confirm",
    "set_preference",
    "resolve",
    "replay_audit",
})

_LAYER_PRIORITY = {
    MemoryLayer.HUMAN_CONFIRMED.value: 3,
    MemoryLayer.SYSTEM_EVIDENCE.value: 2,
    MemoryLayer.OPERATION_PREFERENCE.value: 1,
}
_ALLOWED_FIELDS = {
    "recognize": frozenset({"key", "value", "confidence", "evidence"}),
    "confirm": frozenset({"key", "value", "evidence"}),
    "set_preference": frozenset({"key", "value", "evidence"}),
    "resolve": frozenset({"key"}),
    "replay_audit": frozenset(),
}
_REDACTED = "[REDACTED]"
_SENSITIVE_KEY = re.compile(
    r"(?:api[_-]?key|authorization|cookie|credential|database|file|password|path|prompt|raw|secret|token|transcript|workspace)",
    re.IGNORECASE,
)


def _sanitize(value: Any, key: str = "") -> Any:
    if key and _SENSITIVE_KEY.search(key):
        return _REDACTED
    if isinstance(value, dict):
        return {str(item_key): _sanitize(item_value, str(item_key)) for item_key, item_value in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    if isinstance(value, str):
        return value[:300]
    return copy.deepcopy(value)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class MemoryRecord:
    record_id: str
    key: str
    layer: str
    value: Any
    status: str
    source: str
    confidence: float
    evidence: Any
    created_at: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "key": self.key,
            "layer": self.layer,
            "value": copy.deepcopy(self.value),
            "status": self.status,
            "source": self.source,
            "confidence": self.confidence,
            "evidence": copy.deepcopy(self.evidence),
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "MemoryRecord":
        return cls(
            record_id=str(value.get("record_id") or ""),
            key=str(value.get("key") or ""),
            layer=str(value.get("layer") or ""),
            value=copy.deepcopy(value.get("value")),
            status=str(value.get("status") or ""),
            source=str(value.get("source") or ""),
            confidence=float(value.get("confidence", 0) or 0),
            evidence=copy.deepcopy(value.get("evidence")),
            created_at=str(value.get("created_at") or ""),
        )


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    action: str
    key: str
    payload: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "action": self.action,
            "key": self.key,
            "payload": copy.deepcopy(self.payload),
        }


class _MemoryLedger:
    def __init__(
        self,
        *,
        clock: Callable[[], str] = _utc_now,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        self._clock = clock
        self._id_factory = id_factory or (lambda: uuid.uuid4().hex)
        self._records: dict[str, list[MemoryRecord]] = {}
        self._events: list[AuditEvent] = []

    def record(
        self,
        *,
        key: str,
        layer: MemoryLayer,
        value: Any,
        status: str,
        source: str,
        confidence: float,
        evidence: Any,
    ) -> MemoryRecord:
        record = MemoryRecord(
            record_id=str(self._id_factory()),
            key=key,
            layer=layer.value,
            value=_sanitize(value),
            status=status,
            source=source,
            confidence=max(0.0, min(1.0, float(confidence))),
            evidence=_sanitize(evidence),
            created_at=self._clock(),
        )
        self._records.setdefault(key, []).append(record)
        self._append_event("memory.recorded", key, {"record": record.as_dict()})
        return record

    def resolve(self, key: str, *, include_preferences: bool = False) -> MemoryRecord | None:
        records = self._records.get(key, [])
        candidates = [
            record
            for record in records
            if record.status in {"confirmed", "active"}
            and (include_preferences or record.layer != MemoryLayer.OPERATION_PREFERENCE.value)
        ]
        if not candidates:
            return None
        return max(
            enumerate(candidates),
            key=lambda item: (_LAYER_PRIORITY.get(item[1].layer, 0), item[0]),
        )[1]

    def count(self, layer: MemoryLayer) -> int:
        return sum(
            1
            for records in self._records.values()
            for record in records
            if record.layer == layer.value
        )

    def _append_event(self, action: str, key: str, payload: dict[str, Any]) -> None:
        event_id = f"event-{len(self._events) + 1}"
        self._events.append(AuditEvent(event_id, action, key, _sanitize(payload)))

    def audit(self) -> list[dict[str, Any]]:
        return [event.as_dict() for event in self._events]

    def audit_action(self, action: str, key: str, payload: dict[str, Any]) -> None:
        self._append_event(action, key, payload)

    def replay(self) -> "_MemoryLedger":
        replayed = _MemoryLedger(clock=self._clock, id_factory=self._id_factory)
        for event in self._events:
            if event.action != "memory.recorded":
                continue
            raw_record = event.payload.get("record")
            if not isinstance(raw_record, dict):
                continue
            record = MemoryRecord.from_dict(raw_record)
            replayed._records.setdefault(record.key, []).append(record)
            replayed._events.append(event)
        return replayed


class ControlledMemoryAPI:
    """Small in-memory API boundary for a future model adapter."""

    def __init__(
        self,
        *,
        clock: Callable[[], str] = _utc_now,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        self._ledger = _MemoryLedger(clock=clock, id_factory=id_factory)

    def invoke(self, operation: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if operation not in ALLOWED_OPERATIONS:
            raise ControlError(f"operation is not allowed: {operation}")
        payload = {} if payload is None else payload
        if not isinstance(payload, dict):
            raise ControlError("payload must be an object")
        self._validate_top_level(operation, payload)

        if operation == "recognize":
            return self._recognize(payload)
        if operation == "confirm":
            return self._confirm(payload)
        if operation == "set_preference":
            return self._set_preference(payload)
        if operation == "resolve":
            key = self._required_key(payload)
            resolved = self._ledger.resolve(key)
            self._ledger.audit_action("resolve.requested", key, {})
            return resolved.as_dict() if resolved else {}
        return self._replay_audit()

    def resolve(self, key: str) -> dict[str, Any] | None:
        resolved = self._ledger.resolve(str(key))
        return resolved.as_dict() if resolved else None

    def records(self, layer: MemoryLayer) -> int:
        return self._ledger.count(layer)

    def _recognize(self, payload: dict[str, Any]) -> dict[str, Any]:
        key = self._required_key(payload)
        value = payload.get("value")
        if not isinstance(value, dict):
            value = {"label": "待确认", "unstructured_result": value}
        record = self._ledger.record(
            key=key,
            layer=MemoryLayer.SYSTEM_EVIDENCE,
            value=value,
            status="pending_confirmation",
            source="llm-proposal",
            confidence=payload.get("confidence", 0),
            evidence=payload.get("evidence", ""),
        )
        self._ledger.audit_action("recognize.requested", key, {"record_id": record.record_id})
        return {"status": "pending_confirmation", "memory_layer": record.layer, **record.as_dict()}

    def _confirm(self, payload: dict[str, Any]) -> dict[str, Any]:
        key = self._required_key(payload)
        if "value" not in payload:
            raise ControlError("value is required for confirmation")
        record = self._ledger.record(
            key=key,
            layer=MemoryLayer.HUMAN_CONFIRMED,
            value=payload["value"],
            status="confirmed",
            source="user-confirmation",
            confidence=1.0,
            evidence=payload.get("evidence", ""),
        )
        self._ledger.audit_action("confirm.requested", key, {"record_id": record.record_id})
        return {"status": "confirmed", "memory_layer": record.layer, **record.as_dict()}

    def _set_preference(self, payload: dict[str, Any]) -> dict[str, Any]:
        key = self._required_key(payload)
        if "value" not in payload:
            raise ControlError("value is required for a preference")
        record = self._ledger.record(
            key=key,
            layer=MemoryLayer.OPERATION_PREFERENCE,
            value=payload["value"],
            status="active",
            source="user-preference",
            confidence=1.0,
            evidence=payload.get("evidence", ""),
        )
        self._ledger.audit_action("preference.recorded", key, {"record_id": record.record_id})
        return {"status": "recorded", "memory_layer": record.layer, **record.as_dict()}

    def _replay_audit(self) -> dict[str, Any]:
        replayed = self._ledger.replay()
        resolutions = {}
        for key in replayed._records:
            resolved = replayed.resolve(key)
            if resolved is not None:
                resolutions[key] = resolved.as_dict()
        self._ledger.audit_action("audit.replayed", "", {})
        return {"events": self._ledger.audit(), "replayed_resolution": resolutions}

    @staticmethod
    def _required_key(payload: dict[str, Any]) -> str:
        key = str(payload.get("key") or "").strip()
        if not key or len(key) > 160:
            raise ControlError("key is required and must be short")
        return key

    @staticmethod
    def _validate_top_level(operation: str, payload: dict[str, Any]) -> None:
        allowed = _ALLOWED_FIELDS[operation]
        blocked = next((key for key in payload if str(key) not in allowed), None)
        if blocked is not None:
            raise ControlError(f"field is not allowed: {blocked}")
