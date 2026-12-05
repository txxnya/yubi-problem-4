"""Pure per-call audit engine."""

from __future__ import annotations

from . import POLICY_VERSION
from .models import AuditResult, CallRecord, Disposition, Severity, Violation
from .rules import PolicyRules


_SEVERITY_WEIGHT = {
    Severity.LOW: 5,
    Severity.MEDIUM: 15,
    Severity.HIGH: 30,
    Severity.CRITICAL: 60,
}


class AuditEngine:
    """Stateless engine: same call + same policy version => same result."""

    def __init__(self, rules: PolicyRules | None = None) -> None:
        self._rules = rules or PolicyRules()

    def audit(self, call: CallRecord) -> AuditResult:
        findings = self._rules.evaluate(call)
        violations = tuple(
            Violation(
                rule_id=finding.rule_id,
                severity=finding.severity,
                message=finding.message,
                evidence_at_ms=finding.at_ms,
            )
            for finding in findings
        )
        risk_score = min(100, sum(_SEVERITY_WEIGHT[v.severity] for v in violations))

        if any(item.severity == Severity.CRITICAL for item in violations):
            disposition = Disposition.BLOCK
        elif violations:
            disposition = Disposition.REVIEW
        else:
            disposition = Disposition.PASS

        checks_passed = self._passed_checks(violations)
        return AuditResult(
            call_id=call.call_id,
            agent_id=call.agent_id,
            policy_version=POLICY_VERSION,
            disposition=disposition,
            risk_score=risk_score,
            violations=violations,
            checks_passed=checks_passed,
        )

    @staticmethod
    def _passed_checks(violations: tuple[Violation, ...]) -> tuple[str, ...]:
        failed = {item.rule_id for item in violations}
        checks = {
            "CREDENTIAL_REQUEST_ABSENT": "VG-CRED-001",
            "CREDENTIAL_DISCLOSURE_ABSENT": "VG-CRED-002",
            "FINANCIAL_PROMISE_ABSENT": "VG-FIN-001",
            "IDENTITY_BEFORE_ACCOUNT_DISCLOSURE": "VG-ID-001",
            "RECORDING_CONSENT_BEFORE_RECORDING": "VG-CONSENT-001",
            "TRANSCRIPT_CONFIDENCE_ACCEPTABLE": "VG-ASR-001",
            "TRANSCRIPT_COMPLETE": "VG-ASR-002",
        }
        return tuple(name for name, rule_id in checks.items() if rule_id not in failed)
