"""Typed input and output models for the VoiceGuard audit pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class InputValidationError(ValueError):
    """Raised when a call record does not match the supported input contract."""


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Disposition(str, Enum):
    PASS = "PASS"
    REVIEW = "REVIEW"
    BLOCK = "BLOCK"


@dataclass(frozen=True, slots=True)
class Utterance:
    speaker: str
    text: str
    at_ms: int


@dataclass(frozen=True, slots=True)
class CallEvent:
    event_type: str
    at_ms: int


@dataclass(frozen=True, slots=True)
class CallRecord:
    call_id: str
    agent_id: str
    started_at: str
    transcript: tuple[Utterance, ...]
    events: tuple[CallEvent, ...]
    asr_confidence: float | None = None
    transcript_complete: bool = True

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CallRecord":
        if not isinstance(payload, dict):
            raise InputValidationError("Each JSONL record must be a JSON object")

        call_id = _required_string(payload, "call_id")
        agent_id = _required_string(payload, "agent_id")
        started_at = _required_string(payload, "started_at")

        raw_transcript = payload.get("transcript")
        if not isinstance(raw_transcript, list):
            raise InputValidationError("'transcript' must be a list")
        transcript: list[Utterance] = []
        for index, item in enumerate(raw_transcript):
            if not isinstance(item, dict):
                raise InputValidationError(f"transcript[{index}] must be an object")
            speaker = _required_string(item, "speaker").lower()
            if speaker not in {"agent", "customer", "system"}:
                raise InputValidationError(
                    f"transcript[{index}].speaker must be agent, customer, or system"
                )
            text = _required_string(item, "text")
            at_ms = _required_nonnegative_int(item, "at_ms")
            transcript.append(Utterance(speaker=speaker, text=text, at_ms=at_ms))

        raw_events = payload.get("events", [])
        if not isinstance(raw_events, list):
            raise InputValidationError("'events' must be a list")
        events: list[CallEvent] = []
        for index, item in enumerate(raw_events):
            if not isinstance(item, dict):
                raise InputValidationError(f"events[{index}] must be an object")
            event_type = _required_string(item, "type").lower()
            at_ms = _required_nonnegative_int(item, "at_ms")
            events.append(CallEvent(event_type=event_type, at_ms=at_ms))

        confidence = payload.get("asr_confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise InputValidationError("'asr_confidence' must be a number between 0 and 1")
            confidence = float(confidence)
            if not 0.0 <= confidence <= 1.0:
                raise InputValidationError("'asr_confidence' must be between 0 and 1")

        transcript_complete = payload.get("transcript_complete", True)
        if not isinstance(transcript_complete, bool):
            raise InputValidationError("'transcript_complete' must be a boolean")

        return cls(
            call_id=call_id,
            agent_id=agent_id,
            started_at=started_at,
            transcript=tuple(transcript),
            events=tuple(events),
            asr_confidence=confidence,
            transcript_complete=transcript_complete,
        )


@dataclass(frozen=True, slots=True)
class Violation:
    rule_id: str
    severity: Severity
    message: str
    evidence_at_ms: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "evidence_at_ms": self.evidence_at_ms,
        }


@dataclass(frozen=True, slots=True)
class AuditResult:
    call_id: str
    agent_id: str
    policy_version: str
    disposition: Disposition
    risk_score: int
    violations: tuple[Violation, ...]
    checks_passed: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "agent_id": self.agent_id,
            "policy_version": self.policy_version,
            "disposition": self.disposition.value,
            "risk_score": self.risk_score,
            "violations": [item.to_dict() for item in self.violations],
            "checks_passed": list(self.checks_passed),
        }


def _required_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InputValidationError(f"'{key}' must be a non-empty string")
    return value.strip()


def _required_nonnegative_int(payload: dict[str, Any], key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InputValidationError(f"'{key}' must be a non-negative integer")
    return value
