"""JSONL streaming runner. It keeps only bounded latency samples in memory."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TextIO

from .engine import AuditEngine
from .metrics import AuditMetrics
from .models import CallRecord, Disposition, InputValidationError


def audit_jsonl(
    input_path: str | Path,
    output_path: str | Path,
    errors_path: str | Path | None = None,
) -> dict[str, int | float]:
    engine = AuditEngine()
    metrics = AuditMetrics()
    started = time.perf_counter()
    errors_handle: TextIO | None = None
    if errors_path is not None:
        errors_handle = Path(errors_path).open("w", encoding="utf-8")

    try:
        with Path(input_path).open("r", encoding="utf-8") as source, Path(
            output_path
        ).open("w", encoding="utf-8") as target:
            for line_number, raw_line in enumerate(source, start=1):
                if not raw_line.strip():
                    continue
                call_started = time.perf_counter_ns()
                valid_call = False
                try:
                    payload = json.loads(raw_line)
                    call = CallRecord.from_dict(payload)
                    result = engine.audit(call)
                    target.write(json.dumps(result.to_dict(), separators=(",", ":")) + "\n")
                    valid_call = True
                    if result.disposition == Disposition.PASS:
                        metrics.passed += 1
                    elif result.disposition == Disposition.REVIEW:
                        metrics.review += 1
                    else:
                        metrics.blocked += 1
                except (json.JSONDecodeError, InputValidationError, TypeError) as exc:
                    metrics.invalid += 1
                    if errors_handle is not None:
                        errors_handle.write(
                            json.dumps(
                                {"line": line_number, "error": str(exc)},
                                separators=(",", ":"),
                            )
                            + "\n"
                        )
                finally:
                    if valid_call:
                        metrics.add_latency_ms((time.perf_counter_ns() - call_started) / 1_000_000)
    finally:
        if errors_handle is not None:
            errors_handle.close()

    elapsed = time.perf_counter() - started
    return metrics.to_dict(elapsed)
