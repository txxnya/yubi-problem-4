"""Generate a reproducible synthetic workload and measure the JSONL pipeline."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from voiceguard.streaming import audit_jsonl


def make_call(index: int) -> dict:
    base = {
        "call_id": f"BENCH-{index:06d}",
        "agent_id": f"AGENT-{index % 20:02d}",
        "started_at": "2026-12-05T10:00:00Z",
        "asr_confidence": 0.98,
        "transcript_complete": True,
        "transcript": [{"speaker": "agent", "text": "I can help you with the request.", "at_ms": 1000}],
        "events": [],
    }
    case = index % 20
    if case == 0:
        base["transcript"] = [
            {"speaker": "agent", "text": "Please tell me your OTP.", "at_ms": 1000}
        ]
    elif case == 1:
        base["transcript"] = [
            {"speaker": "agent", "text": "This product provides guaranteed returns.", "at_ms": 1000}
        ]
    elif case == 2:
        base["events"] = [{"type": "recording_started", "at_ms": 500}]
    elif case == 3:
        base["transcript"] = [
            {"speaker": "agent", "text": "Your account balance is 25000 rupees.", "at_ms": 2000}
        ]
        base["events"] = [{"type": "identity_verified", "at_ms": 1000}]
    return base


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calls", type=int, default=100_000)
    args = parser.parse_args()
    if args.calls <= 0:
        parser.error("--calls must be positive")

    with tempfile.TemporaryDirectory(prefix="voiceguard-bench-") as tmp:
        root = Path(tmp)
        input_path = root / "calls.jsonl"
        output_path = root / "results.jsonl"
        errors_path = root / "errors.jsonl"
        with input_path.open("w", encoding="utf-8") as handle:
            for index in range(args.calls):
                handle.write(json.dumps(make_call(index), separators=(",", ":")) + "\n")
        summary = audit_jsonl(input_path, output_path, errors_path)

    summary["workload"] = "synthetic-mixed-policy-cases"
    summary["generated_calls"] = args.calls
    results_path = Path(__file__).resolve().parents[1] / "benchmarks" / "RESULTS.json"
    results_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Saved benchmark summary to {results_path}")
    return 0 if summary["invalid_records"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
