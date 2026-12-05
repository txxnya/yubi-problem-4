"""Deterministic policy rules and timeline invariants.

The rules intentionally inspect agent utterances for agent misconduct. Customer
utterances are not treated as agent violations merely because they mention a
sensitive word or number.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .models import CallRecord, Severity, Utterance, Violation


@dataclass(frozen=True, slots=True)
class RuleFinding:
    rule_id: str
    severity: Severity
    message: str
    at_ms: int | None


# The credential rule requires an action phrase plus a credential type. A bare
# six-digit value (e.g. a ticket/reference number) is not enough to trigger it.
_CREDENTIAL_REQUEST_PATTERNS = (
    re.compile(
        r"\b(?:share|tell|provide|read|send|give|repeat|confirm|enter)\s+"
        r"(?:me\s+)?(?:your\s+)?(?:one[- ]time password|otp|password|passcode|pin)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:what is|what's)\s+(?:your\s+)?(?:one[- ]time password|otp|password|passcode|pin)\b",
        re.IGNORECASE,
    ),
)

_CREDENTIAL_DISCLOSURE = re.compile(
    r"\b(?:your\s+)?(?:otp|one[- ]time password|password|passcode|pin)\s*(?:is|:|equals)\s*"
    r"(?:\d{4,8}|[A-Za-z0-9!@#$%^&*_-]{4,})\b",
    re.IGNORECASE,
)

_FINANCIAL_PROMISE = re.compile(
    r"\b(?:guaranteed?\s+(?:returns?|profits?)|assured\s+returns?|"
    r"risk[- ]free\s+(?:returns?|investment)|cannot\s+lose\s+money)\b",
    re.IGNORECASE,
)

_ACCOUNT_DISCLOSURE = re.compile(
    r"\b(?:your\s+)?(?:account balance|outstanding balance|loan balance|"
    r"transaction history|recent transactions|registered address|"
    r"account number ending)\b",
    re.IGNORECASE,
)


class PolicyRules:
    """Evaluate policy text rules and event-order invariants for one call."""

    def evaluate(self, call: CallRecord) -> tuple[RuleFinding, ...]:
        findings: list[RuleFinding] = []
        agent_utterances = sorted(
            (u for u in call.transcript if u.speaker == "agent"), key=lambda u: u.at_ms
        )

        for utterance in agent_utterances:
            if any(pattern.search(utterance.text) for pattern in _CREDENTIAL_REQUEST_PATTERNS):
                findings.append(
                    RuleFinding(
                        "VG-CRED-001",
                        Severity.CRITICAL,
                        "Agent requested a customer credential or one-time password.",
                        utterance.at_ms,
                    )
                )
            if _CREDENTIAL_DISCLOSURE.search(utterance.text):
                findings.append(
                    RuleFinding(
                        "VG-CRED-002",
                        Severity.CRITICAL,
                        "Agent utterance appears to disclose a credential or one-time password.",
                        utterance.at_ms,
                    )
                )
            if _FINANCIAL_PROMISE.search(utterance.text):
                findings.append(
                    RuleFinding(
                        "VG-FIN-001",
                        Severity.HIGH,
                        "Agent made an absolute or risk-free financial outcome promise.",
                        utterance.at_ms,
                    )
                )

        findings.extend(self._check_account_disclosure(call, agent_utterances))
        findings.extend(self._check_recording_consent(call))

        if call.asr_confidence is not None and call.asr_confidence < 0.80:
            findings.append(
                RuleFinding(
                    "VG-ASR-001",
                    Severity.MEDIUM,
                    "Transcript confidence is below 0.80; send the call for human review.",
                    None,
                )
            )
        if not call.transcript_complete:
            findings.append(
                RuleFinding(
                    "VG-ASR-002",
                    Severity.MEDIUM,
                    "Transcript is marked incomplete; absence of a detected violation is inconclusive.",
                    None,
                )
            )

        return tuple(findings)

    @staticmethod
    def _check_account_disclosure(
        call: CallRecord, agent_utterances: Iterable[Utterance]
    ) -> list[RuleFinding]:
        verification_times = [
            event.at_ms for event in call.events if event.event_type == "identity_verified"
        ]
        disclosure_times = [
            event.at_ms
            for event in call.events
            if event.event_type == "account_data_disclosed"
        ]
        disclosure_times.extend(
            utterance.at_ms
            for utterance in agent_utterances
            if _ACCOUNT_DISCLOSURE.search(utterance.text)
        )

        # Strictly earlier verification is required. Equal timestamps are
        # ambiguous and therefore fail closed rather than assuming ordering.
        findings: list[RuleFinding] = []
        for at_ms in sorted(set(disclosure_times)):
            if not any(verified_at < at_ms for verified_at in verification_times):
                findings.append(
                    RuleFinding(
                        "VG-ID-001",
                        Severity.CRITICAL,
                        "Account-specific data was disclosed before identity verification.",
                        at_ms,
                    )
                )
        return findings

    @staticmethod
    def _check_recording_consent(call: CallRecord) -> list[RuleFinding]:
        consent_times = sorted(
            event.at_ms
            for event in call.events
            if event.event_type == "recording_consent_obtained"
        )
        recording_times = sorted(
            event.at_ms
            for event in call.events
            if event.event_type == "recording_started"
        )
        findings: list[RuleFinding] = []
        for recording_at in recording_times:
            if not any(consent_at < recording_at for consent_at in consent_times):
                findings.append(
                    RuleFinding(
                        "VG-CONSENT-001",
                        Severity.HIGH,
                        "Recording started without a previously recorded customer-consent event.",
                        recording_at,
                    )
                )
        return findings
