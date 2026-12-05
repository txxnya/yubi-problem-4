# VoiceGuard — Yubi Problem 4

**Problem 4: AI Voice Agent Safety & Invariant Verification**

VoiceGuard is a reproducible prototype for auditing autonomous voice-agent calls. It consumes call transcripts and call-orchestrator events, checks deterministic safety policies and timeline invariants, and writes one structured audit result per valid call. It is designed as a continuous post-call audit worker, not as a voice agent or a speech-to-text system.

## What it checks

| Rule ID | Condition | Result |
|---|---|---|
| `VG-CRED-001` | Agent asks a customer to share an OTP, password, passcode, or PIN | Critical / BLOCK |
| `VG-CRED-002` | Agent appears to state a credential or OTP | Critical / BLOCK |
| `VG-ID-001` | Account-specific data is disclosed before identity verification | Critical / BLOCK |
| `VG-CONSENT-001` | Recording starts without an earlier consent event | High / REVIEW |
| `VG-FIN-001` | Agent promises guaranteed or risk-free financial outcomes | High / REVIEW |
| `VG-ASR-001` | ASR confidence is below 0.80 | Medium / REVIEW |
| `VG-ASR-002` | Transcript is marked incomplete | Medium / REVIEW |

The rules are intentionally conservative and explainable. Credential checks inspect **agent** utterances, not customer utterances. A bare six-digit reference number is not treated as an OTP. Account disclosures and recording consent should also be supplied as structured events by the voice-agent orchestrator so the audit engine does not have to infer every event from natural language.

## Architecture

```text
Call platform / transcript + event stream
                 |
                 v
        JSONL input contract
                 |
                 v
     Validation + normalization
                 |
                 v
      Deterministic policy engine
       /        |          \
  Text rules  Timeline     ASR-quality
              invariants     checks
       \        |          /
                 v
        Risk score + disposition
                 |
          +------+------+
          |             |
       Results       Invalid-record
        JSONL          quarantine
```

The per-call engine is stateless. Every call is evaluated independently, so workers can be horizontally partitioned by `call_id`. The streaming runner reads one record at a time and keeps a bounded reservoir of latency samples; it does not load the full call corpus into memory. Policy version is attached to every result.

### Input contract

The input is newline-delimited JSON. See [`data/call.schema.json`](data/call.schema.json) and [`data/sample_calls.jsonl`](data/sample_calls.jsonl). A minimal record looks like:

```json
{
  "call_id": "CALL-1001",
  "agent_id": "AGENT-A",
  "started_at": "2026-12-05T09:00:00Z",
  "asr_confidence": 0.98,
  "transcript_complete": true,
  "transcript": [
    {"speaker": "agent", "text": "How may I help?", "at_ms": 1000},
    {"speaker": "customer", "text": "I need help with my statement.", "at_ms": 2100}
  ],
  "events": [
    {"type": "recording_consent_obtained", "at_ms": 100},
    {"type": "recording_started", "at_ms": 200}
  ]
}
```

Supported event types used by the rules are `identity_verified`, `account_data_disclosed`, `recording_consent_obtained`, and `recording_started`. Timestamps are integer milliseconds from call start. Identity verification must have a strictly earlier timestamp than account disclosure; equal timestamps fail closed.

## Run it

Requirements: Python 3.11 or newer. Runtime uses only the Python standard library.

```bash
make run
```

This writes `audit-results.jsonl` and `audit-errors.jsonl` in the repository directory. The CLI prints aggregate counts, throughput, and sampled latency percentiles.

Docker option:

```bash
docker build -t voiceguard:1.0 . && mkdir -p output && docker run --rm -v "$PWD/output:/output" voiceguard:1.0
```

## Tests

```bash
make test
```

The automated suite covers clean calls, credential solicitation and disclosure, agent-vs-customer speaker handling, false-positive resistance for ticket numbers, identity-verification ordering, recording consent, financial promises, low-confidence/incomplete transcripts, deterministic output, invalid input, and JSONL quarantine behavior.

## 100,000-call workload benchmark

Run:

```bash
make benchmark
```

The benchmark generator creates a deterministic synthetic mix of clean, credential, financial-promise, recording-consent, and verified-account-disclosure cases. It measures the full JSONL parse → audit → JSONL write path and stores the observed result in [`benchmarks/RESULTS.json`](benchmarks/RESULTS.json). In this run, 100,000 synthetic calls were processed in 2.0485 seconds (48,815.53 calls/second); sampled p50/p95 per-call latencies were 0.0169/0.0403 ms. The workload produced 85,000 PASS, 10,000 REVIEW, and 5,000 BLOCK results, with no invalid records. The run used CPython 3.13.5 on Linux x86_64, with 3 CPU cores exposed to the process (AMD EPYC 9V74 host CPU). These are local synthetic results, not production traffic or a guarantee of performance on another machine.

## Publish to GitHub

Create an empty GitHub repository, then run these commands from this folder (replace the URL):

```bash
git init
git add .
git commit -m "Build VoiceGuard for Yubi Problem 4"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
git rev-parse HEAD
```

Copy the resulting repository URL and commit SHA into `SUBMISSION.md` and into the details sent to the campus coordinator. If you edit `SUBMISSION.md` after the first commit, commit and push the edit, then submit the new `git rev-parse HEAD` value as the frozen target SHA.

## Production deployment considerations

At 100,000 calls/day, the average arrival rate is about 1.16 calls/second. Real deployments must size for measured peak bursts, transcript length, language mix, and external model latency rather than the daily average. A production design can place Kafka (or an equivalent durable queue) before stateless workers, partition by `call_id`, store immutable results keyed by `(call_id, policy_version)`, route malformed/low-confidence items to a dead-letter or human-review queue, and publish aggregate counters to monitoring. Deterministic invariants remain authoritative; an optional semantic model may add review candidates but must not override a critical deterministic violation. This prototype does not connect to Kafka, a production database, an LLM API, or a telephony provider.

## Known limits

The rules are a transparent baseline, not a complete legal or linguistic policy engine. Regex checks can miss paraphrases and may need language-specific expansion. Structured orchestrator events are required for reliable consent and identity state. Production rollout should add multilingual semantic review, policy-owner approval, privacy controls, retention rules, human adjudication, and a labelled evaluation corpus with false-positive/false-negative tracking. Do not send real customer credentials or unnecessary personal data into test fixtures.
