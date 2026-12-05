"""Bounded-memory metrics for streaming audit jobs."""

from __future__ import annotations

import random


class AuditMetrics:
    def __init__(self, sample_capacity: int = 4096, seed: int = 0) -> None:
        self.total = 0
        self.passed = 0
        self.review = 0
        self.blocked = 0
        self.invalid = 0
        self._samples: list[float] = []
        self._capacity = sample_capacity
        self._rng = random.Random(seed)

    def add_latency_ms(self, latency_ms: float) -> None:
        self.total += 1
        if len(self._samples) < self._capacity:
            self._samples.append(latency_ms)
        else:
            slot = self._rng.randrange(self.total)
            if slot < self._capacity:
                self._samples[slot] = latency_ms

    def percentile_ms(self, percentile: float) -> float:
        if not self._samples:
            return 0.0
        values = sorted(self._samples)
        index = round((len(values) - 1) * percentile / 100)
        return round(values[index], 4)

    def to_dict(self, elapsed_seconds: float) -> dict[str, int | float]:
        return {
            "calls_processed": self.total,
            "pass": self.passed,
            "review": self.review,
            "block": self.blocked,
            "invalid_records": self.invalid,
            "elapsed_seconds": round(elapsed_seconds, 4),
            "throughput_calls_per_second": round(self.total / elapsed_seconds, 2)
            if elapsed_seconds > 0
            else 0.0,
            "latency_p50_ms_sampled": self.percentile_ms(50),
            "latency_p95_ms_sampled": self.percentile_ms(95),
        }
