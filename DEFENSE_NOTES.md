# Live Defense Notes — VoiceGuard (Problem 4)

Use these as speaking points. Explain what the prototype actually does; do not claim that it is already connected to a live telephony platform.

## 60-second explanation

“My project is VoiceGuard, a safety-auditing framework for autonomous voice-agent calls. It receives a call transcript plus structured events such as identity verification and recording consent. It checks policy rules, validates the order of important events, and produces a PASS, REVIEW, or BLOCK result with evidence timestamps. I used deterministic checks for critical invariants because those must be reproducible and explainable. The prototype processes JSONL incrementally, so it does not need to load all 100,000 calls into memory. It also isolates malformed records and has automated tests for normal and adversarial cases.”

## Questions the engineering panel may ask

**1. Why not use only an LLM to audit every call?**

An LLM can help with nuanced meaning, but its output can vary and it adds latency/cost. Identity-before-disclosure, consent-before-recording, and credential rules should be hard invariants. A future semantic model can add REVIEW flags, but it must not override a deterministic critical violation.

**2. How does it support 100,000 calls per day?**

The average is about 1.16 calls/second, but production capacity must be based on peak bursts. The audit function is stateless per call, so workers can be partitioned by call ID behind a durable queue. The local 100,000-call synthetic test processed about 48,816 calls/second in this environment. That is a prototype benchmark, not a production SLA.

**3. What does BLOCK mean? Does it hang up the call?**

No. BLOCK is the audit disposition for a critical finding. This prototype is a post-call audit worker and does not terminate active calls. A real call platform would use that finding to trigger the organization's approved escalation or containment workflow.

**4. How do you prevent false positives?**

Credential rules inspect agent speech rather than customer speech and require credential-related wording. A six-digit ticket number by itself does not trigger the OTP rule. Regression tests cover both cases. Structured events are preferred for consent and identity because free-text guessing can be ambiguous.

**5. What happens if the transcript is unreliable?**

ASR confidence below 0.80 or an incomplete transcript causes REVIEW. The system does not assume that an undetected violation means the call was safe.

**6. How is identity verification checked?**

The event stream contains `identity_verified` and `account_data_disclosed` events. There must be a verification timestamp strictly earlier than disclosure. Equal timestamps fail closed because event order is ambiguous.

**7. How does it handle malformed input?**

The JSONL runner validates each record independently. Invalid records are written to an error/quarantine file, and later valid calls continue processing.

**8. What are the main limitations?**

The current text rules are English-focused and can miss paraphrases, other languages, sarcasm, or indirect instructions. It requires the call platform to emit trustworthy consent and identity events. It also does not yet have a human-review UI, labelled evaluation corpus, Kafka connector, or production database.

**9. What would you improve next?**

Add language-aware semantic review for ambiguous cases, measure precision and recall on a labelled dataset, add reviewer feedback, and deploy stateless workers behind a durable queue. Add privacy controls, access restrictions, encryption, and retention policies before using real customer calls.

**10. Why is the benchmark not enough to claim production readiness?**

It uses short synthetic English calls and local file I/O. It does not measure real ASR errors, multilingual speech, peak traffic, network/database latency, or external model latency. It proves the prototype runs and gives a reproducible baseline only.

## Important implementation facts to remember

- Runtime dependencies: Python standard library only.
- Policy version: `2026.1`.
- Severity weights: LOW 5, MEDIUM 15, HIGH 30, CRITICAL 60; score is capped at 100.
- Decision: any CRITICAL finding → BLOCK; any other finding → REVIEW; no finding → PASS.
- Benchmark workload: 85% PASS, 10% REVIEW, 5% BLOCK by construction.
- Tests: 15 automated tests, all passing in the prepared environment.
