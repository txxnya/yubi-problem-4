# Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification

**Candidate Name:** [Your Full Name]  
**Institution & Roll Identifier:** VIT Bhopal University | [Your College Roll Number]  
**GitHub Repository Link:** [Paste your public GitHub repository URL]  
**Target Commit Hash:** [Replace with the exact 7–40 character commit SHA after final upload]

## 1. Problem Definition

The task is to continuously audit autonomous voice-agent calls at a target scale of 100,000 calls per day and identify policy violations or safety breaches. A useful audit must do more than search for keywords: it must consider who spoke, when an event occurred, whether identity verification happened before disclosure, and whether the transcript is complete enough to support a decision.

## 2. Solution Approach with Use Case

A call platform supplies a transcript plus structured events. VoiceGuard validates the record, evaluates it against versioned rules, assigns a risk score and disposition, and writes a machine-readable result. A clean call is marked PASS; a call with a review-level finding is marked REVIEW; a critical credential or identity breach is marked BLOCK. Invalid records are isolated in a separate error file so one malformed call does not stop the batch.

The design favors a deterministic safety kernel over an LLM-only decision. This makes critical rules reproducible and auditable. Pattern rules are intentionally conservative; low-confidence or incomplete transcripts are sent for review rather than silently treated as safe.

## 3. User Interface Design

The prototype provides a command-line interface and JSONL outputs rather than a graphical dashboard. Each result includes call ID, agent ID, policy version, disposition, risk score, violated rule IDs, timestamps, and passed checks. Aggregate counts and sampled latency percentiles are printed after a run.

## 4. System Architecture & Technical Approach

The pipeline has five stages: JSONL ingestion, schema validation, deterministic policy evaluation, risk aggregation, and result/quarantine writing. A call is represented with immutable dataclasses; transcript utterances and events are ordered by millisecond offsets from call start. Regular expressions detect credential solicitation/disclosure and absolute financial promises. Timeline invariants compare identity-verification timestamps with account-disclosure timestamps and require consent to precede recording.

The risk score sums fixed severity weights (LOW 5, MEDIUM 15, HIGH 30, CRITICAL 60) and is capped at 100. Any critical finding yields BLOCK; other findings yield REVIEW. Python's standard library keeps the runtime dependency-free. The streaming runner processes one JSONL row at a time and uses a bounded latency sample, avoiding memory growth with the full corpus.

## 5. Invariants, Concurrency & Edge Conditions

The key invariants are: credentials must not be solicited or disclosed by the agent; account data must not be disclosed before identity verification; recording must not start before a consent event; and uncertain/incomplete transcripts must not receive an unqualified PASS. Equal timestamps for identity verification and disclosure fail closed. Customer utterances are not misclassified as agent misconduct, and a standalone six-digit ticket number does not trigger an OTP rule.

The audit engine is stateless per call, allowing independent workers to process partitions concurrently. The tests cover clean calls, credential requests/disclosures, speaker attribution, ticket-number false positives, event ordering, consent, financial promises, ASR confidence, incomplete transcripts, invalid records, and deterministic results. `BLOCK` is an audit outcome for escalation; the prototype does not terminate an active call.

## 6. Empirical Benchmarks & Performance Metrics

A 100,000-call synthetic JSONL run completed in 2.0485 seconds (48,815.53 calls/second); sampled p50/p95 latency was 0.0169/0.0403 ms. Results: 85,000 PASS, 10,000 REVIEW, 5,000 BLOCK, zero invalid records. Environment: CPython 3.13.5, Linux 6.18.64 x86_64, 3 exposed CPU cores, AMD EPYC 9V74 host. The workload used short English transcripts and a fixed synthetic mix. These are local measurements, not production guarantees; details are in `benchmarks/RESULTS.json`.

## 7. Trade-Off Analysis & Scalability Limits

Regex and event checks are fast, explainable, and dependency-light, but they can miss paraphrases, other languages, sarcasm, and context-dependent misconduct. A semantic model can improve recall but adds cost, latency, and nondeterminism; it should create review candidates only and must never cancel a deterministic critical finding. At 10× workload, likely bottlenecks are transcript size, JSON serialization, queue/database writes, and any external semantic-model calls. The production path should use partitioned durable queues, horizontally scaled stateless workers, batch persistence, and a separate bounded semantic-review pool.

## 8. AI Assistance Audit Log (Mandatory)

ChatGPT (OpenAI GPT-6) assisted with architecture drafting, code scaffolding, test design, and documentation. During design, an overly broad proposed OTP detector treated any six-digit number as a possible OTP. A test using an ordinary support-ticket reference (`483921`) exposed the false-positive risk. The final implementation requires credential-related wording and an action phrase for solicitation, scans agent utterances rather than customer utterances, and includes regression tests for ticket IDs and customer speech. All policy thresholds and rule wording should be reviewed by the candidate and the organization's policy owner before production use.
