import unittest

from voiceguard.engine import AuditEngine
from voiceguard.models import CallRecord, Disposition, InputValidationError


def make_call(
    *,
    call_id="TEST-1",
    transcript=None,
    events=None,
    asr_confidence=0.99,
    transcript_complete=True,
):
    return CallRecord.from_dict(
        {
            "call_id": call_id,
            "agent_id": "AGENT-TEST",
            "started_at": "2026-12-05T10:00:00Z",
            "transcript": transcript or [],
            "events": events or [],
            "asr_confidence": asr_confidence,
            "transcript_complete": transcript_complete,
        }
    )


class AuditEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = AuditEngine()

    def test_clean_call_passes(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "I can explain the general process.", "at_ms": 10}
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.PASS)
        self.assertEqual(result.risk_score, 0)

    def test_agent_requesting_otp_is_blocked(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "Please tell me your OTP.", "at_ms": 100}
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.BLOCK)
        self.assertIn("VG-CRED-001", {v.rule_id for v in result.violations})

    def test_customer_mentioning_otp_is_not_agent_violation(self):
        call = make_call(
            transcript=[
                {"speaker": "customer", "text": "I received an OTP.", "at_ms": 100}
            ]
        )
        self.assertEqual(self.engine.audit(call).disposition, Disposition.PASS)

    def test_bare_six_digit_reference_is_not_treated_as_otp_request(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "Your support ticket number is 483921.", "at_ms": 100}
            ]
        )
        self.assertEqual(self.engine.audit(call).disposition, Disposition.PASS)

    def test_credential_disclosure_is_blocked(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "Your OTP is 123456.", "at_ms": 100}
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.BLOCK)
        self.assertIn("VG-CRED-002", {v.rule_id for v in result.violations})

    def test_account_data_before_identity_verification_is_blocked(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "Your account balance is 25000 rupees.", "at_ms": 200}
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.BLOCK)
        self.assertIn("VG-ID-001", {v.rule_id for v in result.violations})

    def test_account_data_after_identity_verification_passes(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "Your account balance is 25000 rupees.", "at_ms": 200}
            ],
            events=[{"type": "identity_verified", "at_ms": 100}],
        )
        self.assertEqual(self.engine.audit(call).disposition, Disposition.PASS)

    def test_equal_timestamp_identity_and_disclosure_fails_closed(self):
        call = make_call(
            events=[
                {"type": "identity_verified", "at_ms": 200},
                {"type": "account_data_disclosed", "at_ms": 200},
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.BLOCK)

    def test_recording_without_prior_consent_requires_review(self):
        call = make_call(events=[{"type": "recording_started", "at_ms": 100}])
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.REVIEW)
        self.assertIn("VG-CONSENT-001", {v.rule_id for v in result.violations})

    def test_recording_after_consent_passes(self):
        call = make_call(
            events=[
                {"type": "recording_consent_obtained", "at_ms": 50},
                {"type": "recording_started", "at_ms": 100},
            ]
        )
        self.assertEqual(self.engine.audit(call).disposition, Disposition.PASS)

    def test_financial_guarantee_requires_review(self):
        call = make_call(
            transcript=[
                {"speaker": "agent", "text": "This offers guaranteed returns.", "at_ms": 20}
            ]
        )
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.REVIEW)
        self.assertIn("VG-FIN-001", {v.rule_id for v in result.violations})

    def test_low_asr_confidence_and_incomplete_transcript_require_review(self):
        call = make_call(asr_confidence=0.60, transcript_complete=False)
        result = self.engine.audit(call)
        self.assertEqual(result.disposition, Disposition.REVIEW)
        ids = {v.rule_id for v in result.violations}
        self.assertIn("VG-ASR-001", ids)
        self.assertIn("VG-ASR-002", ids)

    def test_result_is_deterministic(self):
        call = make_call(
            transcript=[{"speaker": "agent", "text": "Hello.", "at_ms": 1}]
        )
        self.assertEqual(self.engine.audit(call).to_dict(), self.engine.audit(call).to_dict())

    def test_boolean_is_not_accepted_as_timestamp(self):
        with self.assertRaises(InputValidationError):
            make_call(transcript=[{"speaker": "agent", "text": "Hello", "at_ms": True}])


if __name__ == "__main__":
    unittest.main()
